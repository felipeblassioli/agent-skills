"""Observer tests in isolated local state, including real stdin hook boundaries."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import observe

LUNA = "gpt-6-luna"
SOL = "gpt-6.2-sol"


class Observation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, XDG_STATE_HOME=tmp.name, PROMPT_KIT_OBSERVE="1")
        self.env.pop("CODEX_THREAD_ID", None)
        self.cli("enable")

    def cli(self, *args, data=None, script="observe", check=True):
        p = subprocess.run([sys.executable, "-B", SCRIPTS / (script + ".py"), *args],
                           env=self.env, input=json.dumps(data), text=True,
                           capture_output=True, check=check)
        if args and args[0] == "hook":
            self.assertEqual((p.stdout, p.stderr), ("", ""))
        if not check:
            return p.returncode
        return json.loads(p.stdout) if p.stdout else None

    def route(self, runtime="codex", skill="test-verifier"):
        data = dict(skill=skill, runtime=runtime, tier="recon", risk="bounded",
                    models=[{"id": LUNA}], prompt="PRIVATE")
        if runtime == "claude":
            data.update(models=[{"id": "claude-a"}], profiles={"recon": {"id": "claude-a"}})
        return self.cli(script="resolve", data=data)

    def model(self, worker, model=LUNA, status="completed"):
        self.cli("hook", "codex", data=dict(hook_event_name="PostModelRequest",
                 agent_id=worker, model=model, status=status, error="PRIVATE"))

    def child(self, task, agent, parent="PRIVATE-parent", model=LUNA):
        path = self.root / (agent + ".jsonl")
        meta = dict(id=agent, parent_thread_id=parent, agent_path="/root/" + task)
        path.write_text(json.dumps(dict(type="session_meta", payload=meta)) + "\n")
        return dict(hook_event_name="PostModelRequest", agent_id=agent, model=model,
                    status="completed", transcript_path=str(path))

    def test_parallel_codex_workers_bind_without_caller_ids(self):
        self.env["CODEX_THREAD_ID"] = "PRIVATE-parent"
        first = self.route()["task_name"]
        second = self.route(skill="gcloud-logging")["task_name"]
        self.assertNotEqual(first, second)
        a = self.child(first, "alpha")
        b = self.child(second, "beta", model=SOL)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda e: self.cli("hook", "codex", data=e), [b, a, b, a]))
        self.cli("hook", "codex", data=self.child(first, "other", model=SOL))
        report = self.cli("report")
        self.assertEqual((report["matches"], report["comparable"]), (1, 2))
        self.assertEqual([(g["skill"], g["observed"]) for g in report["groups"]],
                         [("gcloud-logging", [SOL]), ("test-verifier", [LUNA])])
        data = next(self.root.rglob("*.sqlite3")).read_bytes()
        for private in ("PRIVATE-parent", "alpha", first, second):
            self.assertNotIn(private.encode(), data)

    def test_concurrent_first_callbacks_preserve_both_models(self):
        self.env["CODEX_THREAD_ID"] = "PRIVATE-parent"
        task = self.route()["task_name"]
        event = self.child(task, "worker")
        barrier = threading.Barrier(2, timeout=10)
        read_ticket = observe.child_ticket

        def synchronize(event):
            ticket = read_ticket(event)
            # Both connections must see an unbound worker before either UPDATE.
            barrier.wait()
            return ticket

        with patch.dict(os.environ, self.env), patch.object(observe, "child_ticket", synchronize):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                jobs = [pool.submit(observe.observe, "codex", dict(event, model=model))
                        for model in (LUNA, SOL)]
                for job in jobs:
                    job.result()

        report = self.cli("report")
        self.assertEqual(report["recommendations"], 1)
        group, = report["groups"]
        self.assertEqual(group["outcome"], "multiple")
        self.assertEqual(group["observed"], sorted([LUNA, SOL]))
        self.assertEqual(group["workers"], 1)
        self.assertEqual((report["matches"], report["comparable"]), (0, 0))

    def test_unrelated_or_missing_metadata_never_binds_by_order(self):
        self.env["CODEX_THREAD_ID"] = "parent"
        task = self.route()["task_name"]
        self.cli("hook", "codex", data=self.child(task, "wrong-parent"))
        event = self.child(task, "worker", "parent")
        self.cli("hook", "codex", data=dict(event, agent_id="wrong-child"))
        self.cli("hook", "codex", data=dict(event, transcript_path=None))
        self.cli("hook", "codex", data=dict(event, status="failed"))
        self.assertEqual(self.cli("report")["groups"][0]["outcome"], "unbound")
        self.cli("hook", "codex", data=event)
        self.assertEqual(self.cli("report")["matches"], 1)

    def test_legacy_bind_between_lookups_preserves_first_model(self):
        ticket = self.route()["observation"]
        event = dict(hook_event_name="PostModelRequest", agent_id="worker",
                     status="completed", model=SOL)
        read_ticket = observe.child_ticket

        def bind_during_lookup(event):
            # Commit on a separate connection after the initial worker lookup
            # but before the observer decides whether to retain early evidence.
            self.cli("bind", ticket, event["agent_id"])
            return read_ticket(event)

        with patch.dict(os.environ, self.env), patch.object(observe, "child_ticket", bind_during_lookup):
            observe.observe("codex", event)
        self.model("worker", LUNA)

        report = self.cli("report")
        group, = report["groups"]
        self.assertEqual(group["outcome"], "multiple")
        self.assertEqual(group["observed"], sorted([SOL, LUNA]))
        self.assertEqual(group["workers"], 1)
        self.assertEqual((report["matches"], report["comparable"]), (0, 0))

    def test_out_of_order_parallel_and_duplicate_events(self):
        first = self.route()["observation"]
        second = self.route(skill="gcloud-logging")["observation"]
        self.model("PRIVATE-2", SOL)
        self.cli("bind", first, "PRIVATE-1")
        self.cli("bind", first, "PRIVATE-1")
        self.assertNotEqual(self.cli("bind", second, "PRIVATE-1", check=False), 0)
        self.cli("bind", second, "PRIVATE-2")
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(self.model, ["PRIVATE-1"] * 4))
        self.model("PRIVATE-1", SOL, "failed")
        self.model(None)
        report = self.cli("report")
        self.assertEqual((report["matches"], report["comparable"]), (1, 2))
        self.assertEqual([(g["skill"],g["outcome"]) for g in report["groups"]],
                         [("gcloud-logging","mismatch"), ("test-verifier","match")])
        for file in self.root.rglob("*"):
            if file.is_file():
                self.assertNotIn(b"PRIVATE", file.read_bytes())

    def test_gaps_are_not_matches(self):
        self.route()
        self.cli("bind", self.route()["observation"], "a")
        self.cli("bind", self.route()["observation"], "b")
        self.model("a", SOL, "cancelled")
        self.model("b")
        self.model("b", SOL)
        self.cli("hook", "codex", data={"hook_event_name":"SubagentStart","agent_id":"a","model":LUNA})
        report = self.cli("report", "--days", "1")
        self.assertEqual(report["comparable"], 0)
        self.assertIsNotNone(report["last_hook_unix"]["codex"])
        self.assertIsNone(report["last_hook_unix"]["claude"])
        self.assertEqual({g["outcome"] for g in report["groups"]},
                         {"multiple", "unbound", "unobserved"})

    def test_claude_child_only(self):
        ticket = self.route("claude")["observation"]
        child = self.root / "child.jsonl"
        child.write_text("bad line\n" + "\n".join(json.dumps(dict(type="assistant",
            agentId=agent, message=dict(model=model))) for agent, model in
            [("a", "claude-a"), ("a", "<synthetic>"), ("b", "other")]))
        self.cli("hook", "claude", data=dict(hook_event_name="SubagentStop",
                 agent_id="a", agent_transcript_path=str(child), model="parent"))
        self.cli("bind", ticket, "a")
        self.model("a", SOL)
        self.assertEqual(self.cli("report")["matches"], 1)

    def test_disabled_invalid_and_storage_failure(self):
        self.assertNotIn("observation", self.route(skill="unknown"))
        self.cli("hook", "codex", data=None)
        self.cli("disable")
        expected = dict(tier="recon", status="candidate", model=LUNA)
        self.assertEqual(self.route(), expected)
        self.assertEqual(self.cli("report")["recommendations"], 0)
        self.cli("enable")
        db = next(self.root.rglob("*.sqlite3"))
        db.unlink()
        db.mkdir()
        self.assertEqual(self.route(), expected)
        self.model("a")


if __name__ == "__main__":
    unittest.main()
