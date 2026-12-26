# Changelog

All notable changes to this skill are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
as recorded in `metadata.json` (or `assets/metadata.json` / registry) for this skill.

## 1.2.0 - 2026-12-26

- Scoped the skill to multi-tier Node/Jest verification. Repository configuration takes precedence over legacy commands and thresholds. Kept evidence helpers and model routing for authorized delegation.
- Fixed JSON output when Docker is missing, removed the empty tier from unmapped-only results, and handled Jest runs with zero test suites.

## 1.1.0 - 2026-12-21

### Changed

- Route isolated test runs through model-recommender and support agents without the Cursor companion.

## [1.0.0] - 2026-03-20

### Added

- Added `CHANGELOG.md`. Earlier releases are summarized from git history and `metadata.json` only.
