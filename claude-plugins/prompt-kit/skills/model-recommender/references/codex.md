# Codex

For a worker, call `list_agent_models` when exposed. Use its current model IDs
and supported reasoning efforts. Check the active spawn schema, agent definition
and instructions for fixed settings, permission to override and context rules.
When full-history forks inherit settings, an override requires a self-contained
brief and `fork_turns="none"` if supported. If history is essential, preserve
inheritance and report the effective parent settings where known. Explicitly
identify when a suggested worker requires a different context arrangement.

For session or fresh-session advice, use the current model picker or the
connected [app server](https://developers.openai.com/codex/app-server/#list-models-modellist)
`model/list` for the same environment. Follow every `nextCursor`, exclude hidden
models, take `model` and `supportedReasoningEfforts[].reasoningEffort`. If the
relevant inventory is inaccessible or incomplete, state that gap. Never start
another client as a proxy for the active one.

Example normalized input (illustrative only, replace with live rows):

```json
{"runtime":"codex","tier":"execution","risk":"bounded","models":[{"id":"gpt-6.2-sol","efforts":["medium","high"]}]}
```

The resolver prefers Luna for retrieval, Sol for execution and Astra for
judgment, with the newest numeric version within a recognized family. Set
`visual: true` for visual inspection or computer use and include only models
known to support the required modality. This prefers Terra on bounded work.
Treat family order and effort preferences as hypotheses. Revisit on changes
to [subagent guidance](https://learn.chatgpt.com/docs/agent-configuration/subagents)
or model roles. Leave unfamiliar families unranked. Never infer a Claude
alias, posture or price from these names.
