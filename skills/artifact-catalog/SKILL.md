---
name: artifact-catalog
description: Looks up, files, or reconciles entries in a personal cross-repo artifact catalog when asked.
---

# Artifact catalog

The personal catalog is `~/agent-knowledge/catalog/ARTIFACT-CATALOG.md`. Use its existing table structure. Reconcile by subject and related PR or issue before adding a row. For a move, update the location and preserve classification, target, and status. Commit authorized catalog edits locally. Keep private artifact URLs in the personal catalog. Shared repository slices, when requested, use paths and PR or issue references and exclude private material.

Classify by lifespan and ownership.

- **commit** Durable decision or reference for the owning repository's docs.
- **convert** Durable knowledge in a one-off format, for conversion to maintained docs.
- **attach** Revision-specific evidence linked to its PR or issue.
- **cross** Material owned by another repository. Record the owning repository.
- **discard** Scratch output or exports without lasting evidence value.

For a full reconciliation, check the current repo, relevant sibling repos, any personal workbench refs (`blassioli:.blassioli/`, inspected without checkout), and published artifacts you can access. Exclude dependency and worktree directories. Report gaps and duplicates. Read-only catalog requests stay read-only.

Catalog access grants no permission to delete artifacts or publish links or repository slices. For a separately authorized evidence cleanup, confirm that the tier is **attach**, the PR or issue has closed, and no open case still references it. A previous cleanup based on PR state alone destroyed both a durable explainer and still-needed evidence.
