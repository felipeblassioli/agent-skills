#!/usr/bin/env bash
# Exercise the deployed skill paths without touching any installed skills.
set -euo pipefail
cd "$(dirname "$0")/.."
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox"
root="$HOME/.agents/skills"
consumers=(
  backend-contract-reconciliation frontend-contract-discovery
  test-verifier gcloud-logging gcp-opentelemetry-nodejs
  gcp-error-reporting-nodejs bmad-specialist
)

for name in model-recommender "${consumers[@]}"; do
  bash scripts/skill-sync.sh --target=agents --skill="$name" >/dev/null
  test -s "$root/$name/SKILL.md" || { echo "Missing installed $name" >&2; exit 1; }
  jq -e --arg name "$name" --slurpfile reg skill-registry.json \
    '.version == $reg[0].skills[$name].version' "$root/$name/metadata.json" >/dev/null
done

for name in "${consumers[@]}"; do
  file="$root/$name/SKILL.md"
  bash scripts/skill-sync.sh --target=claude --skill="$name" >/dev/null
  diff -qr "$root/$name" "$HOME/.claude/skills/$name"
  grep -Fq 'prompt-kit:model-recommender' "$file" || { echo "Missing routing in $name" >&2; exit 1; }
  if grep -En 'model: fast|gpt-[0-9]|claude-(sonnet|opus|haiku|fable)' "$file"; then
    echo "Found a model binding in $name" >&2
    exit 1
  fi
done

router="$root/model-recommender"
for runtime in codex claude; do
  test -s "$router/references/$runtime.md"
done
python3 "$router/evals/test_resolve.py"
echo "Verified installed router and ${#consumers[@]} consumers"
python3 "$router/evals/test_observe.py"
