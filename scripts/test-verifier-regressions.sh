#!/usr/bin/env bash
# Exercise the tier detector with controlled Docker availability.
set -euo pipefail
cd "$(dirname "$0")/.."

fixture_dir=$(mktemp -d)
trap 'rm -rf "$fixture_dir"' EXIT

cat > "$fixture_dir/docker" <<'STUB'
#!/usr/bin/env bash
exit "${TEST_DOCKER_EXIT:-1}"
STUB
chmod +x "$fixture_dir/docker"
export PATH="$fixture_dir:$PATH"

detector=skills/test-verifier/scripts/detect-tiers.sh
repo_path=functions/domain/repositories/accounts.js
schema_path=functions/db/schema/accounts.sql

printf '%s\n' "$repo_path" "$schema_path" |
  TEST_DOCKER_EXIT=1 bash "$detector" |
  jq -e --arg repo "$repo_path" --arg schema "$schema_path" '
    .recommended == ["unit"] and
    .skipped == [{"tier": "integration", "reason": "Docker not running"}] and
    .changed_files == [$repo, $schema] and .unmapped_files == []
  ' >/dev/null

TEST_DOCKER_EXIT=0 bash "$detector" "$repo_path" "$schema_path" |
  jq -e '.recommended == ["unit", "integration"] and .skipped == []' >/dev/null

bash "$detector" unknown/path |
  jq -e '.recommended == [] and .skipped == [] and .unmapped_files == ["unknown/path"]' >/dev/null

echo "Tier detector handles available and missing Docker, and unmapped paths"

cat > "$fixture_dir/no-tests.json" <<'RESULT'
{
  "success": true,
  "numPassedTests": 0,
  "numFailedTests": 0,
  "numPendingTests": 0,
  "numPassedTestSuites": 0,
  "numFailedTestSuites": 0,
  "startTime": 1000,
  "testResults": []
}
RESULT

bash skills/test-verifier/scripts/parse-jest-results.sh "$fixture_dir/no-tests.json" |
  jq -e '.total == 0 and .duration_ms == 0 and .failures == []' >/dev/null

echo "Jest parser retains the zero-test result"
