# Worker model observation

Use this only for an authorized delegation by one of the seven consumers in
`scripts/observe.py`. Include the calling skill's exact directory name as
`skill` in the usual resolver input, one invocation per prospective worker.
Never change placement, model, brief or permissions to obtain a measurement.

## Codex automatic correlation

Keep the dispatching shell's `CODEX_THREAD_ID` intact. Use the returned
`task_name` exactly once as the name of its corresponding worker, including
when launching in parallel. Do not set or guess IDs. If a task name is fixed,
preserve it and leave that observation unbound. No change to the worker
prompt or the trusted hook command is required.

The ticket is a digest of parent thread ID and random task name. A completed
request can claim it only if the child session header identifies that parent
and task, and the child ID equals the hook agent ID. This uses the Codex
0.177.4 rollout format. Recheck after CLI changes. Missing metadata leaves
a gap. Repeated events cannot transfer the ticket to another worker.

## Claude automatic correlation

For each `description_prefix`, use `<prefix> <short description>` in the
corresponding Agent call's description. Preserve the prompt, model and agent
definition. If the description is fixed, leave the recommendation unbound.
Never reuse a prefix or bind a worker ID for these calls.

Claude Code 2.1.348 writes the description to `agent-<id>.meta.json` beside
the child transcript. SubagentStop checks the child path, sidechain header,
session and agent IDs before matching the prefix digest. This relies on a
local file format. Recheck after CLI changes. Missing or incompatible metadata
leaves a gap. The prefix is visible in Claude's task list. The observer stores
only its digest and takes models from child assistant messages.

## Legacy tickets and Codex without a parent thread ID

When the resolver returns `observation`, keep that ticket with this specific
dispatch. Immediately after spawning, run the following from this skill with
the returned child agent ID. For parallel work pair each response with its own
ticket. Use the literal ID from the runtime, never a task name, tool-call ID,
parent session, guessed UUID or the order in which workers finish.

```sh
python3 scripts/observe.py bind "$ticket" "$agent_id"
```

Skip binding if no ID is returned or no worker runs. Never spawn again to
recover a missing measurement. Observer failures do not affect the task.

## Local setup

Observation defaults to off. Both runtimes share the enable flag on this
machine. From the installed model-recommender directory run
`python3 scripts/observe.py enable`. Disable with `python3 scripts/observe.py disable`
or set `PROMPT_KIT_OBSERVE=0` in the runtime environment. Disable leaves the
existing report available.

- Codex users can append the group from `references/codex-hooks.json` to
  `hooks.PostModelRequest` in `$CODEX_HOME/hooks.json` (default `~/.codex`).
  Preserve existing groups. Review and trust the observer with `/hooks` in
  Codex. The hook uses completed status, agent ID, model and transcript
  path. It reads at most the first MiB of the first record for identity.
- Claude Code loads the SubagentStop hook with prompt-kit. Reload the plugin
  after upgrading. It reads assistant model IDs from the child transcript at
  stop. A missing transcript or ID leaves a gap. No parent model is substituted.

## Separate routing checks from usage

Label the recommendation before dispatch. To verify routing or observation,
include `"observation_scope": "verification"` in each resolver input, or
set `PROMPT_KIT_OBSERVATION_SCOPE=verification` for the resolver process
in a dedicated harness. For example, with an authorized worker input:

```sh
PROMPT_KIT_OBSERVATION_SCOPE=verification python3 scripts/resolve.py < worker.json
```

Either verification label takes precedence. Normal work defaults to `usage`,
including application test runs via test-verifier. Missing labels from older
resolvers and invalid values are `unclassified`. Unmarked verification on a
current resolver counts as usage, so check that the label reaches the resolver.
Binding and hook processes need no environment changes. A worker keeps the
purpose of its original recommendation across callbacks.

## Reading the report

The default report covers `usage`. Add `--scope verification` for routing
checks, `--scope unclassified` for unknown provenance or `--scope all` to
audit all groups. Only the selected scope contributes to recommendation,
comparable and match counts, both overall and in `by_runtime`. The
`scope_counts` field always includes recommendation counts for all scopes
in the window. Hook heartbeats describe the runtime across all scopes.

Run `python3 scripts/observe.py report --days 30` for the rolling window in
days (1–30). `enabled` reflects local opt-in only. `last_hook_unix` is the
local time in Unix seconds of the last completed Codex request (including
the parent) or Claude SubagentStop seen by the hook. Null means never seen. Count one recommendation
per ticket created in the window. Group by runtime, skill, required tier,
recommended model, observed model set and outcome. Exact match fraction is
`matches / comparable` where comparable includes only single-model observations.
Zero comparable workers means no estimate. Repeated requests on the same
model count once. Distinct models on one worker give `multiple`. A reused
worker can include follow-up work. Review mismatches for aliases and runtime
overrides before inferring a policy failure.

`unbound` means no child ID was recorded, including proposals never dispatched.
`unobserved` means an ID was bound but model evidence is absent. Check hook
trust and whether the client reports the child ID. Neither counts as disagreement.
The denominator excludes calls bypassing the resolver, pinned or unresolved
choices and missing skill attribution. This does not measure all delegation,
actual effort, cost, correctness or quality.

State lives under `${XDG_STATE_HOME:-~/.local/state}/prompt-kit/model-routing/`.
The SQLite file stores random tickets, timestamps, scope, skill, tier, runtime, model
IDs and hashed worker IDs. While a manual ticket awaits binding, same-runtime child
model evidence may arrive first, including unrelated workers. Unmatched rows
expire after one day, routes after 30 days, on subsequent database access.
No prompt, command, transcript text or raw agent ID is persisted. To erase
history, disable and remove the dedicated database while hooks are idle.
