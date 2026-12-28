# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased] - 2026-12-27

### Summary
Consolidated development, review, architecture, and Python reference skills; adapted `skills/automate/` to Gemini Managed Agents (`antigravity-preview-09-2026`); added `skills/dialogue-graph/`, `skills/codebase-architecture/`, and `skills/code-review-pr-ci/`; and removed deprecated skill directories and `team-skills/`.

### Added
- Added `skills/automate/references/api-and-cli.md`, `skills/automate/references/templates.md`, and executable PEP 723 script `skills/automate/scripts/provision_managed_agent.py` supporting offline `validate`/`dry-run`, `test`, `provision` (paginated credential checks, REST `PATCH` `--update`, `--create-trigger`, `--paused`), `run-now`, `status`, `pause`, `resume`, and `delete`.
- Added `skills/code-review-pr-ci/` consolidating code review, PR splitting, cognitive complexity reduction, PR autopilot (`agents/pr-autopilot.md`), and a portable GitHub CLI CI failure guide (`resources/analyze-ci.md`).
- Added `skills/codebase-architecture/` combining codebase discovery (`scripts/scan.py`), architecture blueprints, PRD, domain modeling, CriticMarkup conversion (`scripts/critic_convert.py`, `references/critique-sample.md`), templates, and `agents/fast-context.md`.
- Added `skills/dialogue-graph/` with importable `scripts/dialogue_graph.py` (optional `graphviz` dependency documented via `uv` instead of root `pyproject.toml`).
- Added `skills/python-repo-rules/references/` guides for `uv` (`uv-package-manager.md`), generalized pytest guidance (`testing-python.md`), parallelization, memory optimization, workload balancing, and distributed workloads.
- Added hermetic unit tests in `tests/test_automate_provision.py`, `tests/test_codebase_scan.py`, and `tests/test_dialogue_graph.py`.

### Fixed
- Fixed Gemini Managed Agents schema validation and docs in `skills/automate/`: `mcp_server.allowed_tools` object array shape, required `injection_location` on `environment_variable` credentials with `jq`-safe creation commands, trigger `status` enum (`active`/`paused`/`error`), MCP tool credential extraction, inline sensitive header checks, `agent_config` preservation in `test`, and false-positive secret redaction.
- Fixed Cloud Run webhook bridge template in `skills/automate/references/templates.md` to enforce a 1 MiB body limit, call `client.aio.interactions.create`, frame untrusted payloads as data, and document replay-window checks.
- Fixed `skills/codebase-architecture/scripts/scan.py` git repo detection, glob expansion, duplicate container output, reachable performance marker checks, streaming manifest previews, word-boundary TODO matching with early cutoff, and executable permissions.
- Fixed broken internal links across `skills/code-review-pr-ci/SKILL.md`, `skills/codebase-architecture/`, and `skills/python-repo-rules/SKILL.md`, and restored `skills/spec-first-architect/SKILL.md` `metadata.version` to `"2.1"`.
- Restored `.localskills.json` on Orca/orchestration skills and reverted unintended EOF-only diffs on untouched skills and `skills/README.md` so `.github/workflows/publish.yml` pushes cleanly.

### Changed
- Rewrote `skills/automate/SKILL.md` for Gemini Managed Agents with interactive trigger mode selection (`cron`, `github-actions`, `cloud-run`), zero-secret Managed Credentials and egress allowlist gates, dual CLI + Python artifacts, and a verification loop.
- Renamed `skills/spec-first-architect-v2/` to `skills/spec-first-architect/` and updated Orca skill guides (`skills/orca-cli/`, `skills/orca-computer-use/`, `skills/orca-linear/`, `skills/orca-per-workspace-env/`, `skills/orchestration/`) and `skills/gay-male-heat/references/sudowrite-plugin.md`.

### Removed
- Removed deprecated duplicate nested skill directories across `skills/` and removed `team-skills/grilling/`, `team-skills/orchestration/`, and `team-skills/research/`.
- Removed empty `skills/python-repo-rules/references/advanced-memory-optimization.md` and unused root `graphviz` dependency from `pyproject.toml` / `uv.lock`.

## [PR-9](https://github.com/jgeofil/agent-skills/pull/9) - 2026-10-29

### Summary
Audited all 8 agent roles in `skills/development-roles/` to eliminate duplicate and overlapping skills, flattened nested plugin containers into standardized skill directories, unswapped inverted API definitions, and optimized progressive disclosure across all skills.

### Added
- Added unified architecture skills `skills/development-roles/architecture-swe/event-sourcing-cqrs/` and `skills/development-roles/architecture-swe/workflow-orchestration/`.
- Added standardized `skills/development-roles/architecture-swe/deployment-validation/SKILL.md` with schema-driven validation and cloud architecture references.
- Added standardized `skills/development-roles/ci-cd-swe/deployment-strategies/SKILL.md` covering zero-downtime, progressive delivery, and GitOps rollouts.
- Added standardized `skills/development-roles/data-scientist/data-pipeline-architecture/SKILL.md` unifying batch, streaming, and Medallion architecture patterns.
- Added progressive disclosure reference guides in `references/implementation-guide.md` across all monolithic skills (>350 lines).

### Fixed
- Fixed swapped skill files between `skills/development-roles/backend-swe/api-contract-normalizer/` and `skills/development-roles/backend-swe/api-endpoint-generator/`.
- Fixed non-standard stub skills (`skills/development-roles/maintenance-swe/explaining-code/`, `skills/development-roles/frontend-swe/state-ux-flow-builder/`, `skills/development-roles/frontend-swe/frontend-refactor-planner/`, and `skills/development-roles/frontend-swe/animation-micro-interaction-pack/`) with complete YAML frontmatter, pedagogical workflows, and implementation matrices.

### Changed
- Standardized YAML frontmatter across all 111 skills (`name`, `description`, `license: MIT`, `metadata: { version: "1.0", category: "<role>" }`), achieving 100% pass rate with zero errors and zero warnings on `skills/development/pr-review/scripts/validate_skills.py`.
- Promoted 10 Python backend skills from `skills/development-roles/backend-swe/python-development/skills/` directly to `skills/development-roles/backend-swe/`.
- Promoted 3 shell scripting skills from `skills/development-roles/ci-cd-swe/shell-scripting/skills/` directly to `skills/development-roles/ci-cd-swe/`.
- Promoted `skills/development-roles/db-management-swe/database-design/skills/postgresql-table-design/` to `skills/development-roles/db-management-swe/postgresql-table-design/`.
- Promoted `api-design-principles`, `architecture-patterns`, and `microservices-patterns` from `system-architecture/skills/` to top-level `skills/development-roles/architecture-swe/`.
- Aligned configuration, error handling, refactoring, and documentation skills with `spec-first-architect-v2` as the authoritative source of truth:
  - Standardized `python-configuration` to enforce Composition Root injection instead of global config imports deep in domain logic.
  - Aligned `error-handling-standardizer` to emphasize typed discriminated error unions (`Result[T, E]`) across cellular boundaries.
  - Aligned `service-layer-extractor` and `frontend-refactor-planner` to specify cellular disposable code generation and reverse ratcheting.
  - Added Operational Runbook guidelines (architecture DAG, env table, IAM, `--dry-run`) to `readme-generator`.
  - Added standardized license and metadata to `spec-first-architect-v2` and `app-architecture`, achieving clean validation pass across `skills/development/`.

### Removed
- Removed empty directory `skills/development-roles/ci-cd-swe/cicd-automation/`.
- Removed redundant overlapping skills in `skills/development-roles/ai-engineering-swe/`: merged `agent-orchestration-planner` into `ai-agent-orchestrator`, `langchain-workflow-builder` into `langchain-architecture`, `rag-pipeline-builder` into `rag-implementation`, `embedding-pipeline-builder` into `embedding-strategies`, `evaluation-harness` into `llm-evaluation`, and `prompt-template-builder` into `prompt-engineering-patterns`.
- Removed overlapping background job skills in `skills/development-roles/backend-swe/`: merged `background-jobs-designer` and `python-background-jobs` into `queue-job-processor`.
- Removed obsolete plugin containers: `system-architecture`, `python-development`, `shell-scripting`, `git-pr-workflows`, `data-engineering`, and `database-design`.
