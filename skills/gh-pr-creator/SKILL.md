---
name: gh-pr-creator
description: Draft, open or update GitHub pull requests with gh for repositories using comment-delimited PR templates and Brazilian Portuguese.
---

# GitHub pull requests

Keep the repository's PR sections and reviewer-owned content. CI may take its markers from the default branch or the organization's `.github` template even when the working branch has its own template. Put missing required markers on equivalent sections.

Preserve each marker pair once. Write between `:init` and `:end`, with at least 10 meaningful characters in each `:init:required` section. HTML comments cannot nest.

Write in Brazilian Portuguese, without hard-wrapping prose. Explain what goes wrong, the behavior that changes, and any decision a reviewer needs to challenge. Omit what the diff already shows.

- Cite only evidence you observed. Distinguish `não executado`, `inconclusivo` and verified results. A post-deploy check should fail if the change had no effect.
- Preserve accurate authorship. Never attest human review or tests you didn't perform. Keep secrets, personal data and internal hosts out of the body.
- Where the analyzer rejects unchecked boxes anywhere in the body (even in comments), express pending items as plain text such as `Revisão humana pendente` if the template permits. Otherwise report the unmet requirement. Never tick a box to pass CI.

Use a Conventional Commit title. Stage the body in `.work/body-pr-<slug>.md` outside version control. Use `gh pr create --body-file` or `gh pr edit <number> --body-file` with that path. For a failed description check, read the analyzer's PR comment for the specific rejection.
