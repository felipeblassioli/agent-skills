---
name: test-verifier
description: Verifies Node or Jest changes across test tiers when tier selection, prerequisites, or combined coverage need judgment.
---

# Test verifier

Use the target repo's test, CI, and coverage configuration to choose checks for the affected behavior. Confirm prerequisites and distinguish failed, skipped, and unrun checks. A zero-test run supplies no behavioral evidence. Confirm the target and authorization of system and smoke tests before using live services. Report commands, outcomes and verification gaps. Collect coverage when requested or needed for the claim.

For projects matching this skill's legacy `functions/` Jest layout, see the [tier command matrix](assets/tier-command-matrix.md). Confirm the repo actually defines those scripts and thresholds. That layout collects coverage for unit, integration, functional, and functional-HTTP tiers. It merges Istanbul `coverage-final.json` files and reports totals in `coverage-summary.json`. Use fresh files from the tested revision. Thresholds in the matrix apply only to unit coverage. These are layout-specific defaults.

- [detect-tiers.sh](scripts/detect-tiers.sh) reads changed paths on stdin and suggests tiers for the legacy layout.
- [run-tier.sh](scripts/run-tier.sh) runs a matching Jest npm script and keeps JSON evidence. Pass `--tier` and `--workdir`. Add `--coverage` for the `:cov` variant. Use distinct output paths for concurrent runs.
- [parse-jest-results.sh](scripts/parse-jest-results.sh) summarizes a Jest JSON result. [coverage-summary.sh](scripts/coverage-summary.sh) summarizes an Istanbul coverage file. Apply its optional thresholds only where the owning project uses them.

If delegating an authorized verification in Codex or Claude, use `model-recommender` (`prompt-kit:model-recommender` in Claude) to resolve placement and model before dispatch. Independent checks need isolated outputs. Serialize checks that share mutable fixtures.
