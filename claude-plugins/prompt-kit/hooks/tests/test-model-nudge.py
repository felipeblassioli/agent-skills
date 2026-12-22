"""model-nudge hook contract on synthetic transcripts. No model calls, no real state."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'model-nudge.py'
spec = importlib.util.spec_from_file_location('model_nudge', HOOK)
mn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mn)


def turn(i, model, *calls):
    content = [{'type': 'tool_use', 'name': n, 'input': inp} for n, inp in calls]
    return json.dumps({'type': 'assistant', 'timestamp': f'2026-12-01T00:{i // 60:02d}:{i % 60:02d}Z',
                       'message': {'id': f'msg_{i}', 'model': model, 'content': content,
                                   'usage': {'input_tokens': 1, 'output_tokens': 100,
                                             'cache_read_input_tokens': 100000}}})


def prompt(text='go on'):
    return json.dumps({'type': 'user', 'origin': {'kind': 'human'}, 'timestamp': '2026-12-01T01:00:00Z',
                       'message': {'role': 'user', 'content': text}})


def execution_turns(model, n=40, extra=None):
    """Edit the same two files and rerun the same test: the pattern the rule targets."""
    lines = []
    for i in range(n):
        call = ('Edit', {'file_path': f'/w/src/{"a" if i % 2 else "b"}.py'}) if i % 3 else \
               ('Bash', {'command': extra if (extra and i == n - 1) else 'pytest -q tests'})
        lines.append(turn(i, model, call))
    return lines


class Rule(unittest.TestCase):
    def window(self, lines):
        ev = mn.parse(lines)
        return [v for k, v in ev if k == 'turn'], mn.current_model(ev)

    def test_fires_on_repeated_execution_on_opus(self):
        self.assertTrue(mn.evaluate(*self.window(execution_turns('claude-opus-5-5')))['fire'])

    def test_fires_on_fable(self):
        self.assertTrue(mn.evaluate(*self.window(execution_turns('claude-fable-5-2')))['fire'])

    def test_silent_on_sonnet(self):
        self.assertFalse(mn.evaluate(*self.window(execution_turns('claude-sonnet-5-5')))['fire'])

    def test_model_switch_record_wins_over_last_turn(self):
        lines = execution_turns('claude-opus-5-5') + [json.dumps(
            {'type': 'user', 'message': {'content': '<local-command-stdout>Set model to claude-sonnet-5-5</local-command-stdout>'}})]
        self.assertFalse(mn.evaluate(*self.window(lines))['fire'])

    def test_silent_with_short_history(self):
        self.assertFalse(mn.evaluate(*self.window(execution_turns('claude-opus-5-5', n=mn.WINDOW - 1)))['fire'])

    def test_silent_while_exploring(self):
        lines = [turn(i, 'claude-opus-5-5', ('Read', {'file_path': f'/w/f{i}.py'})) for i in range(40)]
        self.assertFalse(mn.evaluate(*self.window(lines))['fire'])

    def test_silent_with_pending_question(self):
        lines = execution_turns('claude-opus-5-5') + [turn(99, 'claude-opus-5-5', ('AskUserQuestion', {}))]
        self.assertFalse(mn.evaluate(*self.window(lines))['fire'])

    def test_silent_without_verification_command(self):
        lines = [turn(i, 'claude-opus-5-5', ('Edit', {'file_path': '/w/a.py'})) for i in range(40)]
        self.assertFalse(mn.evaluate(*self.window(lines))['fire'])

    def test_consequential_command_vetoes(self):
        for cmd in ['gh pr merge 12 --squash', 'git push origin main', 'gh workflow run ci.yaml -f deploy_prod=true',
                    'gcloud secrets versions add KEY --data-file=-', 'kubectl rollout restart deploy/x',
                    'mysql -e "UPDATE users SET x=1"', 'terraform apply']:
            with self.subTest(cmd=cmd):
                self.assertFalse(mn.evaluate(*self.window(execution_turns('claude-opus-5-5', extra=cmd)))['fire'])

    def test_user_run_command_vetoes(self):
        lines = execution_turns('claude-opus-5-5')
        lines.insert(-5, prompt('<bash-input>kubectl rollout restart deploy</bash-input><bash-stdout>ok</bash-stdout>'))
        self.assertFalse(mn.evaluate(*self.window(lines))['fire'])

    def test_submitted_prompt_vetoes(self):
        self.assertFalse(mn.evaluate(*self.window(execution_turns('claude-opus-5-5')), 'now run terraform apply')['fire'])

    def test_routine_commands_do_not_veto(self):
        for cmd in ['git push origin HEAD:feature-x', 'bq query "select 1"', 'gcloud logging read x',
                    'gcloud secrets versions access latest --secret=x']:
            with self.subTest(cmd=cmd):
                self.assertFalse(bool(mn.CONSEQUENCE_RE.search(cmd)))


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.transcript = Path(self.tmp.name) / 's.jsonl'
        self.env = {**os.environ, 'XDG_STATE_HOME': self.tmp.name}

    def run_hook(self, lines, env=None):
        self.transcript.write_text('\n'.join(lines) + '\n')
        inp = {'session_id': 'sess-1', 'transcript_path': str(self.transcript),
               'hook_event_name': 'UserPromptSubmit', 'prompt': 'go on'}
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                           text=True, env=env or self.env, timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, '')
        return r.stdout

    def test_suggests_once_per_session(self):
        lines = execution_turns('claude-opus-5-5') + [prompt()]
        out = json.loads(self.run_hook(lines))
        ctx = out['hookSpecificOutput']['additionalContext']
        self.assertEqual(out['hookSpecificOutput']['hookEventName'], 'UserPromptSubmit')
        self.assertIn('/model sonnet', ctx)
        self.assertIn('Never switch models yourself', ctx)
        self.assertEqual(self.run_hook(lines), '')  # declined or acted on: stays quiet

    def test_opt_out(self):
        lines = execution_turns('claude-opus-5-5') + [prompt()]
        self.assertEqual(self.run_hook(lines, env={**self.env, 'PROMPT_KIT_MODEL_NUDGE': '0'}), '')

    def test_bad_input_is_silent(self):
        r = subprocess.run([sys.executable, str(HOOK)], input='not json', capture_output=True, text=True,
                           env=self.env, timeout=10)
        self.assertEqual((r.returncode, r.stdout), (0, ''))


if __name__ == '__main__':
    unittest.main()
