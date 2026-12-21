"""Local, opt-in worker observation. Hook commands never emit instructions."""
import argparse
import collections
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import time

SKILLS = {
    "backend-contract-reconciliation", "frontend-contract-discovery",
    "test-verifier", "gcloud-logging", "gcp-opentelemetry-nodejs",
    "gcp-error-reporting-nodejs", "bmad-specialist",
}
DAY = 86400
SCOPES = ("usage", "verification", "unclassified")


def directory():
    base = os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(base) / "prompt-kit/model-routing"


def enabled():
    return os.getenv("PROMPT_KIT_OBSERVE") != "0" and (directory() / "enabled").is_file()


def worker_id(agent):
    if not isinstance(agent, str) or not agent.strip():
        raise ValueError("missing agent ID")
    return hashlib.sha256(agent.encode()).hexdigest()


def database():
    root = directory()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(root / "observations.sqlite3", timeout=1)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS routes(
            ticket TEXT PRIMARY KEY, created INTEGER, runtime TEXT, skill TEXT,
            tier TEXT, recommended TEXT, worker TEXT, UNIQUE(runtime, worker));
        -- Older installed resolvers insert seven positional values into routes.
        -- Their records stay unclassified until independently identified.
        CREATE TABLE IF NOT EXISTS route_scopes(
            ticket TEXT PRIMARY KEY, scope TEXT NOT NULL
            CHECK(scope IN ('usage', 'verification', 'unclassified')));
        CREATE TRIGGER IF NOT EXISTS expire_route_scope AFTER DELETE ON routes
        BEGIN
            DELETE FROM route_scopes WHERE ticket=OLD.ticket;
        END;
        CREATE TABLE IF NOT EXISTS evidence(
            runtime TEXT, worker TEXT, model TEXT, seen INTEGER,
            PRIMARY KEY(runtime, worker, model));
    """)
    now = int(time.time())
    with db:
        db.execute("DELETE FROM routes WHERE created < ?", (now - 30 * DAY,))
        db.execute("""DELETE FROM evidence WHERE seen < ? AND NOT EXISTS
                      (SELECT 1 FROM routes WHERE routes.worker=evidence.worker
                       AND routes.runtime=evidence.runtime)""", (now - DAY,))
    return db


def codex_ticket(parent, task):
    return hashlib.sha256(f"{parent}\0{task}".encode()).hexdigest()


def child_ticket(event):
    # Codex CLI 0.177.4 returns a task path to the caller. The child's
    # session_meta header connects that path to the ID on PostModelRequest.
    path = Path(event.get("transcript_path") or "")
    if path.suffix != ".jsonl" or path.is_symlink() or not path.is_file():
        return None
    with path.open("rb") as stream:
        line = stream.readline(1024 * 1024)
    try:
        record = json.loads(line)
    except ValueError:
        return None
    if not isinstance(record, dict) or record.get("type") != "session_meta":
        return None
    meta = record.get("payload")
    if not isinstance(meta, dict) or meta.get("id") != event["agent_id"]:
        return None
    parent = meta.get("parent_thread_id")
    task = str(meta.get("agent_path", "")).split("/")[-1]
    if parent and re.fullmatch(r"route_[0-9a-f]{24}", task):
        return codex_ticket(parent, task)
    return None


def claude_ticket(event):
    # Claude Code 2.1.348 saves Agent.description beside the child transcript.
    # Only accept the runtime's child path and matching session/worker header.
    path = Path(event.get("agent_transcript_path") or "").expanduser()
    session = event.get("session_id")
    agent = event["agent_id"]
    if (not session or path.parent.parent.name != session or
            path.parent.name != "subagents" or path.name != f"agent-{agent}.jsonl"):
        return None
    meta = path.with_suffix(".meta.json")
    if any(f.is_symlink() or not f.is_file() for f in (path, meta)):
        return None
    try:
        with path.open("rb") as stream, meta.open("rb") as sidecar:
            header = json.loads(stream.readline(1024 * 1024))
            info = json.loads(sidecar.read(1024 * 1024))
    except (OSError, ValueError):
        return None
    if (not isinstance(header, dict) or header.get("sessionId") != session or
            header.get("agentId") != agent or header.get("isSidechain") is not True or
            not isinstance(info, dict)):
        return None
    description = info.get("description")
    if isinstance(description, str):
        prefix = description.partition(" ")[0]
        if re.fullmatch(r"route_[0-9a-f]{24}", prefix):
            return hashlib.sha256(prefix.encode()).hexdigest()
    return None


def observation_scope(request):
    # A verification harness may wrap an otherwise ordinary dispatch.
    labels = (os.getenv("PROMPT_KIT_OBSERVATION_SCOPE", "usage"),
              request.get("observation_scope", "usage"))
    if "verification" in labels:
        return "verification"
    return "usage" if labels == ("usage", "usage") else "unclassified"


def recommend(request, result):
    skill = request.get("skill")
    if not enabled() or skill not in SKILLS or "model" not in result:
        return
    token = secrets.token_hex(12)
    parent = os.getenv("CODEX_THREAD_ID") if request["runtime"] == "codex" else None
    task = "route_" + token
    if request["runtime"] == "claude":
        ticket = hashlib.sha256(task.encode()).hexdigest()
        field = "description_prefix"
    elif parent:
        ticket = codex_ticket(parent, task)
        field = "task_name"
    else:
        ticket = token
        field = "observation"
    with closing(database()) as db, db:
        db.execute("INSERT INTO routes VALUES(?,?,?,?,?,?,NULL)",
                   (ticket, int(time.time()), request["runtime"], skill,
                    result["tier"], result["model"]))
        db.execute("INSERT INTO route_scopes VALUES(?,?)", (ticket, observation_scope(request)))
    result[field] = token if field == "observation" else task


def bind(ticket, agent):
    worker = worker_id(agent)
    with closing(database()) as db, db:
        updated = db.execute("""UPDATE routes SET worker=? WHERE ticket=? AND length(ticket)=24
                                AND (worker IS NULL OR worker=?)""",
                             (worker, ticket, worker))
        if updated.rowcount != 1:
            raise ValueError("unknown or already bound ticket")


def claude_models(event):
    # SubagentStop.model can describe the parent. Only read the child transcript.
    path = Path(event["agent_transcript_path"]).expanduser()
    if not path.is_file() or path.is_symlink() or path.suffix != ".jsonl":
        return
    with path.open("rb") as stream:
        for line in stream:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict) or record.get("type") != "assistant":
                continue
            if record.get("agentId", event["agent_id"]) != event["agent_id"]:
                continue
            yield (record.get("message") or {}).get("model")


def observe(runtime, event):
    if runtime == "codex":
        if event.get("hook_event_name") != "PostModelRequest" or event.get("status") != "completed":
            return
        models = [event.get("model")]
    else:
        if event.get("hook_event_name") != "SubagentStop":
            return
        models = claude_models(event)

    # A heartbeat distinguishes no recommendations from a hook that never ran.
    (directory() / (runtime + ".seen")).touch(mode=0o600)
    if not event.get("agent_id"):
        return
    worker = worker_id(event["agent_id"])
    # Preserve pre-binding evidence for Claude and legacy manual tickets.
    now = int(time.time())
    with closing(database()) as db, db:
        bound = db.execute("SELECT 1 FROM routes WHERE runtime=? AND worker=?",
                           (runtime, worker)).fetchone()
        if not bound:
            ticket = child_ticket(event) if runtime == "codex" else claude_ticket(event)
            if ticket:
                # Finish transcript I/O before taking the SQLite write lock.
                models = list(models)
                # Another first callback may have claimed this ticket for the same worker.
                bound = db.execute("""UPDATE OR IGNORE routes SET worker=?
                                      WHERE runtime=? AND ticket=?
                                      AND (worker IS NULL OR worker=?)""",
                                   (worker, runtime, ticket, worker)).rowcount
        if not bound:
            # A legacy bind can commit after the first lookup. Check both
            # sides of that transition in one SQLite snapshot.
            eligible = db.execute("""SELECT 1 FROM routes WHERE runtime=? AND
                (worker=? OR (worker IS NULL AND length(ticket)=24 AND created>=?))
                LIMIT 1""", (runtime, worker, now - DAY)).fetchone()
            if not eligible:
                return
        names = {m for m in models if isinstance(m, str) and
                 re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}", m)}
        db.executemany("INSERT OR IGNORE INTO evidence VALUES(?,?,?,?)",
                       [(runtime, worker, model, now) for model in names])


def summary(counts):
    return dict(recommendations=sum(counts.values()),
                comparable=counts["match"] + counts["mismatch"], matches=counts["match"])


def report(days, scope="usage"):
    scope_counts = dict.fromkeys(SCOPES, 0)
    by_runtime = {runtime: collections.Counter() for runtime in ("codex", "claude")}
    counts = collections.Counter()
    with closing(database()) as db, db:
        rows = db.execute("""SELECT r.runtime, skill, tier, recommended, r.worker,
            GROUP_CONCAT(e.model), COALESCE(s.scope, 'unclassified')
            FROM routes r LEFT JOIN route_scopes s ON s.ticket=r.ticket
            LEFT JOIN evidence e
            ON r.runtime=e.runtime AND r.worker=e.worker AND e.seen>=r.created
            WHERE r.created>=? GROUP BY r.ticket""", (int(time.time()) - days * DAY,))
        for runtime, skill, tier, expected, worker, models, label in rows:
            scope_counts[label] += 1
            if scope != "all" and scope != label:
                continue
            actual = tuple(sorted(models.split(","))) if models else ()
            if not worker:
                outcome = "unbound"
            elif not actual:
                outcome = "unobserved"
            elif len(actual) > 1:
                outcome = "multiple"
            else:
                outcome = "match" if actual[0] == expected else "mismatch"
            counts[runtime, skill, tier, expected, actual, outcome, label] += 1
            by_runtime[runtime][outcome] += 1
    totals = collections.Counter()
    groups = []
    for (runtime, skill, tier, expected, actual, outcome, label), count in sorted(counts.items()):
        totals[outcome] += count
        groups.append(dict(scope=label, runtime=runtime, skill=skill, tier=tier, recommended=expected,
                           observed=actual, outcome=outcome, workers=count))
    seen = {}
    for runtime in ("codex", "claude"):
        heartbeat = directory() / (runtime + ".seen")
        seen[runtime] = int(heartbeat.stat().st_mtime) if heartbeat.exists() else None
    return dict(enabled=enabled(), last_hook_unix=seen, days=days, scope=scope,
                scope_counts=scope_counts, **summary(totals),
                by_runtime={key: summary(value) for key, value in by_runtime.items()},
                groups=groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("enable", "disable"):
        sub.add_parser(action)
    link = sub.add_parser("bind")
    link.add_argument("ticket")
    link.add_argument("agent_id")
    sub.add_parser("hook").add_argument("runtime", choices=["codex", "claude"])
    view = sub.add_parser("report")
    view.add_argument("--scope", choices=(*SCOPES, "all"), default="usage",
                      help="Select recommendations by purpose (default: usage)")
    view.add_argument("--days", type=int, default=30, choices=range(1, 31))
    args = parser.parse_args()
    if args.action == "hook":
        try:
            if enabled():
                observe(args.runtime, json.load(sys.stdin))
        except Exception:
            # A telemetry failure must not affect the worker or expose hook input.
            pass
    elif args.action == "bind":
        if enabled():
            bind(args.ticket, args.agent_id)
    elif args.action == "report":
        print(json.dumps(report(args.days, args.scope), indent=2))
    elif args.action == "enable":
        directory().mkdir(mode=0o700, parents=True, exist_ok=True)
        (directory() / "enabled").touch(mode=0o600)
    else:
        (directory() / "enabled").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
