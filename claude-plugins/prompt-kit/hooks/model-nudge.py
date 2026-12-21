#!/usr/bin/env python3
"""prompt-kit model nudge: suggest Sonnet when an Opus/Fable main session is only executing.

Hook mode (UserPromptSubmit, stdin = hook JSON):
    model-nudge.py
  Reads the tail of the session transcript, scores the last WINDOW assistant turns
  against model-profiles.md `execution_signals.de_escalate_when`, and when they look
  like execution (edits and commands repeating an established pattern, with a
  verification command) adds one short additionalContext note asking Claude to
  suggest `/model sonnet` to the user. Never switches the model. Fires at most once
  per session: a suggestion the user does not act on counts as declined.
  Silent (no output) otherwise. Disable with PROMPT_KIT_MODEL_NUDGE=0.

Replay mode (offline validation of the same scoring function):
    model-nudge.py replay [--since YYYY-MM-DD] [--projects DIR] [--json]
  Walks main-session transcripts, evaluates the rule at every human prompt exactly
  as the hook would, and reports where it first fires and what the remaining turns
  cost on the session's model vs the same token counts at Sonnet prices.

Signal proxies, one per de_escalate_when item, computed on recent turns only so the
hook reads a bounded tail of transcripts that reach hundreds of MB:
  - "stateable contract and a verification command" -> a test/build/lint/check
    command ran in the window.
  - "repeats a pattern already established" -> most tool calls hit a target
    (file, command head) already used earlier in the window, and most are edits
    or shell commands rather than reading, searching or delegating.
  - "narrating procedure rather than deciding" -> no AskUserQuestion / plan mode
    in the window.
  routing_rubric.consequence_override vetoes: any command (Claude's, or the user's
  `!cmd` or prompt) in the last VETO_LOOKBACK turns that mutates outside the
  worktree (secret versions, cluster/infra apply, deploy or release workflows,
  merges, pushes to main, SQL writes).
The hook only nominates; the note asks Claude to confirm with what it knows.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

WINDOW = 30            # assistant turns scored; also the minimum history before firing
VETO_LOOKBACK = 100    # turns searched for consequential commands. Replay 2026-12-21: a
                       # 30-turn veto missed production cutovers run in bursts; 100 caught them
MIN_ACTION = 0.6       # share of tool calls that are Edit/Write/Bash
MIN_REPEAT = 0.5       # share of tool calls whose target already appeared in the window
TAIL_BYTES = 8 << 20   # transcript bytes read by the hook

ACTION_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit", "Bash"}
DECISION_TOOLS = {"AskUserQuestion", "EnterPlanMode", "ExitPlanMode"}
VERIFY_RE = re.compile(
    r"\b(pytest|unittest|jest|vitest|mocha|go test|cargo (test|check|clippy)|tsc|eslint|ruff|mypy"
    r"|npm (run )?(test|lint|build|check)|pnpm (run )?(test|lint|build|check)|yarn (test|lint|build)"
    r"|make (test|check|lint)|bats|shellcheck|--check|test-\S+\.(py|sh))\b"
)
# routing_rubric.consequence_override: work that mutates outside the worktree keeps the
# deliberation floor however repetitive it looks. Replay 2026-12-21: without this veto,
# production key-rotation and cutover sessions were flagged. Read-only cloud/database
# queries and feature-branch pushes are routine and do not veto (a broader pattern
# that matched them suppressed every flag).
CONSEQUENCE_RE = re.compile(
    r"secrets? versions? (add|destroy|disable)|kubectl (apply|delete|rollout|scale|edit|patch)"
    r"|terraform (apply|destroy)|helm (upgrade|install|uninstall|rollback)|gh pr merge"
    r"|gh (workflow|run) (run|rerun)|gh release create|deploy_prod|--prod\b"
    r"|git push\S* .*\b(main|master)\b|git push .*(--force|-f\b)"
    r"|\b(DROP|TRUNCATE|DELETE FROM|INSERT INTO|ALTER TABLE)\b|\bUPDATE \w+ SET\b",
    re.I,
)
TIER_PREFIXES = ("claude-opus", "claude-fable")

# $/MTok: in, out, cache_read, cache_write_5m, cache_write_1h. Source: model-profiles.md
# pricing (verified 2026-10-08); Fable 5.2 assumed equal to the 5.1 entry.
PRICES = {
    "opus": (4, 20, 0.20, 5, 8),
    "fable": (10, 50, 0.25, 12.5, 20),
    "sonnet": (2, 10, 0.10, 2.5, 4),
    "haiku": (0.10, 0.50, 0.01, 0.125, 0.2),
}


# ---------------------------------------------------------------- transcript parsing

def _target(name: str, inp: dict) -> str:
    if name == "Bash":
        cmd = re.sub(r"^\s*(cd\s+\S+\s*&&\s*)+", "", inp.get("command", ""))
        return "Bash:" + " ".join(cmd.split()[:2])
    path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path")
    return f"{name}:{path}" if path else name


def parse(lines):
    """Return events: ('turn', dict) per assistant message id, ('prompt', {ts, text}) per
    human prompt, ('model', id) per /model switch. Main-loop records only. A prompt's
    text is also attached to the preceding turn, so a window carries the commands the
    user ran themself (`!cmd` arrives as a <bash-input> prompt, not a tool call)."""
    turns: dict[str, dict] = {}
    events = []
    last = None
    for line in lines:
        if '"assistant"' not in line and '"user"' not in line:  # cheap skip before json.loads
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("isSidechain"):
            continue
        msg = r.get("message") or {}
        if r.get("type") == "assistant":
            mid = msg.get("id")
            model = msg.get("model", "")
            if not mid or model == "<synthetic>":
                continue
            t = turns.get(mid)
            if t is None:
                t = turns[mid] = {"id": mid, "model": model, "calls": [], "user_text": [], "usage": {},
                                  "ts": r.get("timestamp")}
                events.append(("turn", t))
                last = t
            u = msg.get("usage") or {}
            if u.get("output_tokens", 0) >= t["usage"].get("output_tokens", -1):
                t["usage"] = u
            for c in msg.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    t["calls"].append((c.get("name", ""), _target(c.get("name", ""), c.get("input") or {}),
                                       (c.get("input") or {}).get("command", "")))
        else:
            content = msg.get("content")
            if isinstance(content, str) and content.startswith("<local-command-stdout>Set model to "):
                events.append(("model", content.split("Set model to ", 1)[1].split("<")[0].strip()))
                continue
            origin = (r.get("origin") or {}).get("kind")
            if origin == "human" or (origin is None and not r.get("isMeta") and isinstance(content, str)
                                     and not content.startswith(("<", "This session is being continued"))):
                text = content if isinstance(content, str) else " ".join(
                    c.get("text", "") for c in content or [] if isinstance(c, dict))
                events.append(("prompt", {"ts": r.get("timestamp") or "", "text": text}))
                if last is not None:
                    last["user_text"].append(text)
    return events


# ---------------------------------------------------------------- the rule

def evaluate(recent: list[dict], model: str, prompt: str = "") -> dict:
    """Score the recent assistant turns plus the prompt being submitted.
    Pure function shared by hook and replay."""
    window = recent[-WINDOW:]
    lookback = recent[-VETO_LOOKBACK:]
    calls = [c for t in window for c in t["calls"]]
    out = {"model": model, "turns": len(window), "calls": len(calls), "fire": False}
    if not model.startswith(TIER_PREFIXES) or len(window) < WINDOW or not calls:
        return out
    seen, repeats = set(), 0
    for _, target, _ in calls:
        repeats += target in seen
        seen.add(target)
    action = sum(n in ACTION_TOOLS for n, _, _ in calls) / len(calls)
    repeat = repeats / len(calls)
    verify = [cmd for n, _, cmd in calls if n == "Bash" and VERIFY_RE.search(cmd)]
    decisions = sum(n in DECISION_TOOLS for n, _, _ in calls)
    texts = ([c[2] for t in lookback for c in t["calls"] if c[0] == "Bash"]
             + [x for t in lookback for x in t["user_text"]] + [prompt])
    consequential = sum(bool(CONSEQUENCE_RE.search(x)) for x in texts)
    out.update(action=round(action, 2), repeat=round(repeat, 2), verify=len(verify), decisions=decisions,
               consequential=consequential, verify_example=(verify[-1][:80] if verify else ""))
    out["fire"] = bool(action >= MIN_ACTION and repeat >= MIN_REPEAT and verify
                       and not decisions and not consequential)
    return out


def current_model(events) -> str:
    model = ""
    for kind, v in events:
        if kind == "turn":
            model = v["model"]
        elif kind == "model":
            model = v
    return model


# ---------------------------------------------------------------- hook mode

def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "prompt-kit" / "model-nudge"


def read_tail(path: str, nbytes: int = TAIL_BYTES) -> list[str]:
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - nbytes))
        data = f.read().decode("utf-8", "replace")
    lines = data.splitlines()
    return lines[1:] if size > nbytes else lines  # first line may be cut


def hook() -> int:
    if os.environ.get("PROMPT_KIT_MODEL_NUDGE") == "0":
        return 0
    try:
        inp = json.load(sys.stdin)
        sid, path = inp["session_id"], inp["transcript_path"]
    except (ValueError, KeyError):
        return 0
    marker = state_dir() / sid
    if marker.exists() or not path or not os.path.exists(path):
        return 0
    events = parse(read_tail(path))
    recent = [v for k, v in events if k == "turn"][-VETO_LOOKBACK:]
    r = evaluate(recent, current_model(events), str(inp.get("prompt") or ""))
    if not r["fire"]:
        return 0
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(r) + "\n")
    note = (
        f"prompt-kit model nudge (once per session): this main session runs on {r['model']}. "
        f"Its last {r['turns']} turns were {int(r['action'] * 100)}% edits/commands, {int(r['repeat'] * 100)}% "
        f"on targets already used, with a verification command (`{r['verify_example']}`) and no open decision "
        "- the model-profiles.md execution_signals.de_escalate_when pattern. Check it against what you know: "
        "if the remaining work is execution (a stated contract, checked by a command), end your reply with one "
        "line suggesting `/model sonnet` for the rest of this task, and why. Say nothing about the model if "
        "the work ahead still needs judgment you can name, or touches production, credentials or another "
        "irreversible step (routing_rubric.consequence_override). Never switch models yourself; this note "
        "will not repeat in this session."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
    return 0


# ---------------------------------------------------------------- replay mode

def family(model: str) -> str:
    for k in PRICES:
        if k in model:
            return k
    return ""


def cost(u: dict, fam: str) -> float:
    p = PRICES.get(fam)
    if not p:
        return 0.0
    cc = u.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens", 0) or 0
    w5m = (u.get("cache_creation_input_tokens", 0) or 0) - w1h
    return (u.get("input_tokens", 0) * p[0] + u.get("output_tokens", 0) * p[1]
            + u.get("cache_read_input_tokens", 0) * p[2] + max(w5m, 0) * p[3] + w1h * p[4]) / 1e6


def context_tokens(u: dict) -> int:
    return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0))


def replay_session(path: Path, since: str, counted: set) -> dict | None:
    """`counted` holds message ids already billed to another file: forks and resumes
    copy their parent's history, so a turn is costed only in the first file seen."""
    with open(path, encoding="utf-8", errors="replace") as f:
        events = parse(f)
    turns = [v for k, v in events if k == "turn"]
    if not turns or (turns[-1]["ts"] or "") < since:
        return None
    for t in turns:
        t["dup"] = t["id"] in counted
        counted.add(t["id"])
    total = sum(cost(t["usage"], family(t["model"])) for t in turns if not t["dup"])
    res = {"session": path.stem, "project": path.parent.name, "turns": len(turns),
           "prompts": sum(k == "prompt" for k, _ in events), "cost": round(total, 2),
           "main_model": max({t["model"] for t in turns}, key=lambda m: sum(t["model"] == m for t in turns))}
    seen_turns: list[dict] = []
    model = ""
    for kind, v in events:
        if kind == "turn":
            seen_turns.append(v)
            model = v["model"]
        elif kind == "model":
            model = v
        elif kind == "prompt" and v["ts"] >= since and not (seen_turns and seen_turns[-1]["dup"]):
            # a prompt inside history copied from a parent session was already judged there
            r = evaluate(seen_turns[-VETO_LOOKBACK:], model, v["text"])
            if r["fire"]:
                rest = [t for t in turns[len(seen_turns):] if not t["dup"]]
                actual = sum(cost(t["usage"], family(t["model"])) for t in rest)
                sonnet = sum(cost(t["usage"], "sonnet") for t in rest)
                # switching models rewrites the whole cached prefix once at the new model's 1h write price
                ctx = context_tokens(seen_turns[-1]["usage"]) if seen_turns else 0
                switch = ctx * PRICES["sonnet"][4] / 1e6
                res.update(flag_turn=len(seen_turns), flag_ts=v["ts"], remaining_turns=len(rest),
                           remaining_cost=round(actual, 2), remaining_at_sonnet=round(sonnet + switch, 2),
                           saving=round(actual - sonnet - switch, 2), signal=r)
                break
    return res


def replay(argv: list[str]) -> int:
    import argparse
    from datetime import date, timedelta
    ap = argparse.ArgumentParser(prog="model-nudge.py replay")
    ap.add_argument("--since", default=(date.today() - timedelta(days=30)).isoformat())
    ap.add_argument("--projects", default=str(Path.home() / ".claude" / "projects"))
    ap.add_argument("--json", action="store_true", help="one JSON line per session")
    a = ap.parse_args(argv)
    rows, counted = [], set()
    cutoff = date.fromisoformat(a.since)
    files = [p for p in Path(a.projects).glob("*/*.jsonl")  # top level only: subagents/ excluded
             if date.fromtimestamp(p.stat().st_mtime) >= cutoff]
    for p in sorted(files, key=lambda p: p.stat().st_birthtime if hasattr(p.stat(), "st_birthtime") else p.stat().st_mtime):
        r = replay_session(p, a.since, counted)
        if r:
            rows.append(r)
            if a.json:
                print(json.dumps(r))
    if a.json:
        return 0
    tier = [r for r in rows if r["main_model"].startswith(TIER_PREFIXES)]
    flagged = [r for r in rows if "flag_turn" in r]
    print(f"sessions {len(rows)}  opus/fable-main {len(tier)}  cost ${sum(r['cost'] for r in rows):,.0f}"
          f"  opus/fable-main cost ${sum(r['cost'] for r in tier):,.0f}")
    print(f"flagged {len(flagged)}  remaining cost ${sum(r['remaining_cost'] for r in flagged):,.0f}"
          f"  same turns at sonnet (+switch) ${sum(r['remaining_at_sonnet'] for r in flagged):,.0f}"
          f"  saving ${sum(r['saving'] for r in flagged):,.0f}")
    for r in sorted(flagged, key=lambda r: -r["saving"])[:25]:
        s = r["signal"]
        print(f"  {r['session'][:8]} {r['project'][-28:]:28} turn {r['flag_turn']:>4}/{r['turns']:<4} "
              f"rest ${r['remaining_cost']:>7.2f} -> ${r['remaining_at_sonnet']:>7.2f}  "
              f"act {s['action']} rep {s['repeat']} `{s['verify_example'][:40]}`")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "replay":
        sys.exit(replay(sys.argv[2:]))
    sys.exit(hook())
