---
name: codebase-architecture
description: Analyze codebase structure and generate architecture documentation.
---

<!-- @format -->

## Exploration and Discovery

Follow instructions in [Acquire codebase knowledge](./references/acquire-codebase-knowledge.md) to map, document, or onboard into an existing codebase. Trigger for prompts like "map this codebase", "document this architecture", "onboard me to this repo", or "create codebase docs". Do not trigger for routine feature implementation, bug fixes, or narrow code edits unless the user asks for repository-level discovery.

### Fast Context

Dispatch the FastContext agent in [Fast Context](./references/fast-context.md) to quickly find relevant code locations in an existing codebase for cold-start orientation, broad cross-file localization, or when a direct search failed. Skip it when the exact file or symbol is already named.

### Comprehensive Architecture Documentation

Follow instructions in [Architecture Blueprint Generator](./references/architecture-blueprint-generator.md) to generate comprehensive project architecture blueprints and high-level architectural documentation for existing codebases.
