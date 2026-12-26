---
name: do-pragmatically-deliver
description: Delivers or resumes a multi-story epic when related work may already be implemented, in flight, or superseded.
---

# Deliver an epic

Reconcile the requested outcome against current code, tests, and relevant linked or overlapping issues and PRs. Check shipped behavior even when its issue is open, and check remaining behavior even when its PR is merged. Identify work already in flight or displaced by another change before choosing a slice. Keep acceptance criteria that depend on another owner visible while advancing work you can deliver.

Deliver coherent, independently verifiable slices. Use evidence that could show the slice failed its acceptance criteria. For fresh-worktree verification, check that dependencies and workspace links resolve the checkout under test. Reusing another checkout's install can produce false passes and failures.

Keep confirmed behavior, unresolved criteria, and in-flight work together so the epic can resume. If authorized to update the tracker, revise the epic or its existing reconciliation note. Tracker edits and actions on related issues or PRs follow their own scope and authority.
