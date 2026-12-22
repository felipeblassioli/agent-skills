# Claude Code

Read `~/.claude/model-profiles.md` on every invocation. If absent or invalid,
report unavailable profile data and withhold target, effort and posture.
Use the shared skill for placement and tier. Apply local constraints and
report conflicts without weakening its consequence floor.

Parse every fenced `yaml` block and merge the top-level mappings. Use:

- `routing_rubric.where`, `.tier`, and `.consequence_override`.
- `execution_signals` (see legacy compatibility below): `.escalate_when`,
  `.de_escalate_when`, and `.session_lifecycle`.
- `tier_to_model`, `delegation_aliases`, and the target profile resolved below.
- **Top-level** `staleness_rule` and `context_cost_rule`; neither is under `meta`.

**Profile compatibility.** If any profile declares `model_id` or
`delegation_alias`, require both on every profile and resolve exactly one matching
`model_id`; check its tier and alias. Partial adoption is invalid. If none declares
these fields, accept the legacy format: resolve the proposed target from
`tier_to_model` and its unique tier profile as a candidate. Before using its
settings or prompt posture, verify that the profile key and cited model source
identify that target. Tier membership alone is not identity proof. If unresolved,
emit the placement/tier/proposed target but mark profile identity unverified and
withhold profile-derived effort/settings/posture. Do not invent identity fields.

The `reassess_when` and `reassess` fields may both be absent in legacy files;
use their `escalate_when` events as **reassessment triggers**, applying the shared reassessment
section. If either new field exists, require both. No shared-file rewrite is needed.
Parsing or inconsistent bindings remain defects; surrounding prose is no substitute.

## Match the current surface

Use the active session's `/model` choices for session advice. For a worker,
inspect the selected definition, installed Agent/Task schema, defaults, provider
overrides and [precedence](https://code.claude.com/docs/en/sub-agents#choose-a-model).
Require live evidence connecting a selectable alias or definition to the exact
model ID in this account. An alias enum alone establishes syntax only. If this
evidence is inaccessible, report an unresolved target. You may quote a profile
proposal separately, clearly unverified. Never run a paid task to test access.

Normalize verified model IDs into `models`. Separately build `profiles` keyed by
tier from verified profile bindings. Split `effort_range` on pipes, use [] for
`none`, and take `preferred` from the tier's effort. Apply `staleness_rule`
independently to API and prompting evidence. Withhold unverifiable settings or
posture on the affected side only. Use supported efforts from the live surface
in `models`, omitting unknowns. Example with synthetic identifiers:

```json
{"runtime":"claude","tier":"execution","risk":"bounded","models":[{"id":"example-model","efforts":["high"]}],"profiles":{"execution":{"id":"example-model","efforts":["medium","high"],"preferred":"high"}}}
```

The resolver checks exact IDs from the requested tier upward. Name any fallback
and use **its** profile. Preserve an agent definition that already resolves to
the target. Otherwise propose the matching `delegation_aliases` value only if
the installed schema accepts it and precedence permits it. Never send a full ID
to an alias-only field or assume omission guarantees inheritance. For sessions
give the model ID. Omit unsupported effort parameters. For handoffs,
`tailor-to-fable` preserves the selected tier unless escalation is requested.
