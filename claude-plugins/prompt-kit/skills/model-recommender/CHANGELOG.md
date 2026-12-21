# Changelog

## 0.7.0 - 2026-12-21

### Changed

- Default reports to ordinary usage, with per-runtime totals. Separate routing checks and unclassified history. Use `--scope all` for the combined view.
- Record the purpose at recommendation time for both Claude and Codex. Existing tickets without labels remain unclassified.

## 0.6.1 - 2026-12-21

### Fixed

- Distinguish the caller's delegation decision from a successful resolver result (`candidate`) so authorized dispatches proceed.

## 0.6.0 - 2026-12-21

### Added

- Link Claude recommendations to workers automatically through a single-use Agent description prefix at SubagentStop. Keep manual binding for legacy tickets.

## 0.5.2 - 2026-12-21

### Fixed

- Retain the first model when a legacy worker binding commits during a callback. A later switch now reports `multiple` and stays out of the match rate.

## 0.5.1 - 2026-12-21

### Fixed

- Preserve both model IDs when the first two callbacks for one Codex worker race. Report the worker once as `multiple` and exclude it from the match rate.

## 0.5.0 - 2026-12-21

### Added

- Automatically match parallel Codex workers by parent thread and unique task name. Verify the child ID against completed request evidence.

## 0.4.0 - 2026-12-21

### Added

- Compare worker model recommendations with opt-in local Codex and Claude evidence by exact child ID. Report gaps separately.

## 0.3.0 - 2026-12-21

### Added

- Share placement, consequence and reassessment rules with Codex. Rank candidates from live inventory and omit unsupported effort.

### Changed

- Require verified Claude runtime bindings for selection. Keep profile-only recommendations explicitly unverified.

## 0.2.1 - 2026-09-09

### Fixed

- Support legacy profiles without migration; make reassessment decisions explicit and restore invocation cues.

- Separate context reset from capability escalation; reassess failed checks and constraint authority first.
- Resolve exact model/profile identity, respect effective agent selection, and omit unsupported effort.
- Treat economic conclusions as hypotheses and reapply consequence floors on de-escalation.

Evidence: plugin `docs/evidence.md`, "Conservative routing corrections". New
behavioral cases are specifications; no with-skill versus baseline delta is claimed.

## 0.2.0 - 2026-09-09

### Changed

- **Placement is now the first decision.** The skill answers `Where`
  (this session / delegate / fresh session) before tier and effort. Evidence from
  1151 local transcripts: the execution and recon tiers appear almost exclusively
  as subagents (Sonnet 5 — 9853 sidechain assistant messages vs 177 in a main
  loop; Haiku 4.5 — 2445 vs 0), and every sampled invocation of this skill was in
  fact asking what to hand a subagent, not what to run a chat on.
- Routing is driven by task characteristics plus observed execution signals rather
  than a static archetype list, and `consequence_override` lets reversibility
  raise or lower a tier the task shape suggested.
- Output contract: `Where` / `Verdict` / `Target` / `Prompt` / `Watch`. `Target`
  carries a model string for session work and a `delegation_aliases` alias for
  delegated work — never a string in the alias position.
- Staleness is now reported per half (`api_verified` / `prompting_verified`) so a
  profile with current API facts is not flagged wholesale.

### Added

- Mid-run mode: reads `execution_signals` to answer escalate / de-escalate /
  compact / hand off / restart, and requires `session_lifecycle.externalize`
  before the last three.
- A fired `escalate_when` plus distrust of the current framing routes to a **fresh
  session**, not to a higher tier in place — a long session defends its own earlier
  conclusions.
- De-escalation is called out as the under-used direction: after a diagnosis lands,
  the remainder usually has a stateable contract and is delegable.
- Emits the signal that would change the verdict, so a routing call stays
  reviewable instead of being a one-shot guess.

## 0.1.0 - 2026-07-05

### Added

- Initial release. Task → archetype → tier + effort verdict, then resolves the
  model string from `~/.claude/model-profiles.md` `tier_to_model`.
- Runtime parse of the shared `model-profiles.md` yaml blocks (`routing_rubric`,
  `tier_to_model`, per-model profiles, `meta.staleness_rule`); no inline routing
  data in the skill.
- Per-phase routing for multi-phase tasks (plan/implement/review).
- Graceful staleness: emits tier + effort and flags the model string as
  unresolved rather than guessing when the table is stale or the file is missing.
- `evals/evals.json` (6 cases) + a bootstrap baseline snapshot.
