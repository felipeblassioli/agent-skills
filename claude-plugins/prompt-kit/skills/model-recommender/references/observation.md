# Worker model observation

Use this only for an authorized delegation by one of the seven consumers in
`scripts/observe.py`. Include the calling skill's exact directory name as
`skill` in the usual resolver input, one invocation per prospective worker.
Never change placement, model, brief or permissions to obtain a measurement.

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
  Codex. The hook reads only the completed status, agent ID and model.
- Claude Code loads the SubagentStop hook with prompt-kit. Reload the plugin
  after upgrading. It reads assistant model IDs from the child transcript at
  stop. A missing transcript or ID leaves a gap. No parent model is substituted.

## Reading the report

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
The SQLite file stores random tickets, timestamps, skill, tier, runtime, model
IDs and hashed worker IDs. While a ticket awaits binding, same-runtime child
model evidence may arrive first, including unrelated workers. Unmatched rows
expire after one day, routes after 30 days, on subsequent database access.
No prompt, command, transcript text or raw agent ID is persisted. To erase
history, disable and remove the dedicated database while hooks are idle.
