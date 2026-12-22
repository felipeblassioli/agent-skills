---
name: model-recommender
description: >-
  Recommend placement, model and reasoning effort in Codex or Claude Code. Use
  when choosing a model, before authorized subagent delegation, splitting work
  into phases, or reassessing a stuck investigation. Handles "delegate this?",
  "escalate?", "which model?" and "start fresh?".
---

# Model routing

Give advice only. Never switch models, launch a probe run, authorize delegation
or expand permissions. Preserve explicit user choices and fixed agent settings.
Check those choices against live availability instead of substituting a default.
Apply this procedure independently to each phase.

## Decide placement and capability

1. Keep framing, integration, final judgment and context-dependent work in
   `session`. Consider `delegate` only for separable work with a bounded brief,
   permitted actions, verifier and expected evidence. Stay inline if recreating
   context outweighs the benefit. Use `fresh_session` for independent
   re-derivation when the framing is suspect. Keep the tier unless there is
   independent evidence to change it.
2. Classify the work by the weakest capability that can verify the result.

   | Tier | Condition |
   | --- | --- |
   | recon | Isolated retrieval, summaries, running prescribed checks |
   | execution | Reversible patterned edits, integration or debugging with a known target and effective verifier |
   | deliberation | Unclear framing, architecture, adversarial diagnosis, incomplete verification or final judgment |
   | escalation | Evidenced capability limit, exceptional cost of error or explicit request |

3. Set risk to `consequential` for decisions or changes affecting persistent
   state, published contracts, credentials, concurrency, destructive actions or
   external side effects. Floor these at deliberation, including after a
   downgrade. A named test must actually cover the failure. Use `bounded` for
   isolated reversible work. Flag any explicit choice below the floor.
4. Read **only the active adapter** for live discovery and effective selection.
   Use [Codex](references/codex.md) or [Claude Code](references/claude.md).
   If the runtime is unknown, give placement and tier only.

## Resolve against live evidence

Refresh at the decision point. Use one inventory per account, runtime and
selection surface. Never borrow the parent's picker for a worker, combine
catalogs, or infer access from documentation, a profile or a previous run.

Run `python3 scripts/resolve.py` relative to this skill, passing JSON on stdin.
Supply `runtime` (`codex` or `claude`), `tier`, `risk` and `models` (live rows
with exact `id` and optional `efforts` array). See the adapter for other fields.
For authorized worker recommendations, include the caller's exact skill name
as `skill` in each resolver input. Run the resolver once per worker in the
dispatching session. For runs designed to test model routing, hooks or the
report itself, include `"observation_scope": "verification"` on every such
resolver input. Ordinary work (including verifying application tests) defaults
to `usage`. Do not infer purpose from the skill name or task tier.

In Codex, pass each returned `task_name` verbatim to
its own `spawn_agent` call. In Claude, when `description_prefix` is returned,
start that Agent call's `description` with the exact prefix, a space and the
usual description. Keep it out of the worker prompt. Use each prefix once,
even in parallel. Both hooks correlate IDs automatically. Never run `bind`
for these routes. Only a legacy `observation` field requires
[manual binding](references/observation.md). Never change model choice or permissions to collect data.

For a pinned model, check exact membership directly and skip automatic ranking.
For pinned effort, check support on that model and never silently substitute.

Decide placement before calling the resolver. You supply the `delegate`
verdict. The resolver returns `status: candidate` for a resolved model and
never returns `delegate`. For an authorized delegation with that verdict,
use the candidate subject to the active adapter. If effort is absent, omit
the parameter and report unsupported or unverified as appropriate. On missing
evidence, invalid input or no suitable candidate, report unresolved and name
the missing check. Never equate a higher effort with a higher capability tier.
If already on the strongest available model, say when no upgrade is established.
Verify actual execution separately in task metadata before attributing usage.

## Reassess

Repeated failures, disputed constraints and elapsed time trigger reassessment.
Inspect the failed check, constraint authority, tooling and evidence first.
Correct invented requirements or missing context at the same tier. Escalate in
place for demonstrated capability gaps with trusted context. For a repetitive
remainder, reassess verifier coverage and consequences before lowering the tier.
Before a restart or handoff, record objective, decisions, constraint sources,
evidence, retracted hypotheses, open questions, allowed actions and return format.
Allow confirmation, refutation or an inconclusive result.

## Output

```
Where:   session | delegate | fresh_session — <reason>
Verdict: <tier> tier, effort <supported value | not supported | unverified> — <reason>
Target:  <session model | effective agent definition | proposed call value | unresolved>
Context: <inherited history or isolated brief; required evidence and return contract>
Prompt:  <verified profile delta, or unavailable>
Watch:   <observation and the reassessment or routing change it warrants>
```

For delegation, `Target` identifies the source of effective selection and whether
it is verified configuration, a proposal, or observed execution. Do not equate
these states. For phased work, emit one compact record per phase.

Treat context savings as a hypothesis. Report parent context,
all-agent usage, verification/rework and elapsed time separately; retrospective
list-price repricing is neither measured savings nor an actual subscription bill.
