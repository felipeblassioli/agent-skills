# Skill authoring checklist

A skill earns its place when it adds reusable knowledge, tooling, or constraints that materially change what an agent does. Use the [maintenance model](../ADR/ADR-0002-governed-skill-maintenance-model.md) for package and release ownership.

- **Trigger.** Name the task and when it applies. Check a nearby request that should take a different path when the change affects discovery.
- **Content.** Keep evidence-bearing constraints, tool entrypoints, and judgment calls in `SKILL.md`. Link to longer, task-specific material when needed. Match instructions to consequence and keep authorization requirements tied to the action.
- **Verification.** Use the smallest check that could change your decision. Compare the new instructions with the existing version or no skill when generic guidance may be redundant. Check executable helpers with representative inputs.
- **Packaging.** Registry skills need `SKILL.md`, `metadata.json`, and a matching registry entry. For a version bump, align metadata, registry, and changelog. Bundled skills release with their owning pack. Validate root skill packages with `bash scripts/validate-skill.sh skills/<name>`.

The Claude Code edit hook surfaces validation findings. The release workflow runs its own checks.
