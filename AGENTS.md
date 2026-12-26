# AGENTS.md

This is the public, personal `felipeblassioli/agent-skills` repository. Keep private and employer-specific material out of the repo. Scan the staged diff with `git diff --cached | bash scripts/hooks/scope-guard.sh` before committing when your harness does not run the Claude Code scope hook. Review the diff for sensitive context the scanner cannot recognize.

## Find the owning artifact

- **Registry skills** live under `skills/` and are versioned in `metadata.json` and `skill-registry.json`. For behavior changes, update both versions and the skill changelog. Use [the skill authoring checklist](docs/specs/skill-authoring-checklist.md) and `bash scripts/validate-skill.sh skills/<name>`. For build-backed skills, edit `rules/` and regenerate the configured output with `pnpm build` in `packages/react-best-practices-build/`.
- **Cursor packs** live under `packs/` and are registered in `cursor-pack-registry.json`. `pack.json` owns the install map, including bundled skills, which release with the pack. Read the pack's release docs before changing its install behavior. Validate with `bash scripts/cursor-pack-verify.sh --pack=<name>`.
- **Claude marketplace plugins** live under `plugins/` and `claude-plugins/`. For plugin and cross-runtime export changes, use [the packaging ADR](docs/ADR/ADR-0004-cross-runtime-agent-packaging-model.md) and [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json).
- **Maintained scripts** may have an owning `scripts/<tool>/SPEC.md` and tests. Check these before changing CLI behavior, safety rules, persistence, or backups.

[The maintenance workflow](docs/specs/artifact-maintenance-workflow.md) covers maturity, release evidence, and backlog routing. Keep repo-wide instructions here and put artifact-specific details with the artifact. Record changes to cross-cutting guidance in the root changelog.

## Preview and release

- Skills use `bash scripts/skill-sync.sh --skill=<name> --dry-run`. Use `bash scripts/skill-version.sh <name> patch|minor|major` to bump versions.
- Packs use `scripts/cursor-pack-sync.sh` and `scripts/cursor-pack-restore.sh`. See [the pack guide](docs/cursor-packs.md) for targets, profiles, and backup recovery.

## Contributions

Use Conventional Commits with the skill name as scope for skill changes. Separate content, registry/version bumps, and unrelated build changes. Commit regenerated output with its rule sources. A skill import can include its initial registry entry.

Use `<type>/<short-description>` branches. Write PRs in English with a Conventional Commits title and [.github/pull_request_template.md](.github/pull_request_template.md), including actual validation results. Target `felipeblassioli/agent-skills` and pass `--repo felipeblassioli/agent-skills` to `gh` PR commands. Create PRs against `main` unless the user names a different base.
