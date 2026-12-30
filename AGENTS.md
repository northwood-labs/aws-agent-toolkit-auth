# Agent Guidance

This document orients AI agents working on `aws-agent-toolkit-auth`. Read this first; it points to detailed references that you should load only when relevant to your current task.

## What this project is

A command-line launcher that runs `aws sso login --profile <profile>` and then replaces its own process with `uvx mcp-proxy-for-aws@latest` against the AWS MCP endpoint. Standard library only at runtime.

## Project layout

```text
src/aws_agent_toolkit_auth/
  __init__.py        # Package marker (no logic)
  cli.py             # Sole module: arg parsing, sign-in, proxy startup
tests/
  _helpers.py        # Shared test doubles for process execution
  test_cli.py        # Tests for main() with process execution replaced
  test_prop_*.py     # Property-based tests (hypothesis)
```

## Technology stack

| Tool         | Purpose                                              | Invocation                                     |
|--------------|------------------------------------------------------|------------------------------------------------|
| `uv`         | Package manager, virtualenv, build, publish          | `uv sync`, `uv build`, `uv publish`            |
| `ruff`       | Linting + formatting (replaces black, isort, flake8) | `uv run ruff check .` / `uv run ruff format .` |
| `zuban`      | Type checking (Rust-based, mypy-compatible)          | `uv run zuban check src/`                      |
| `tryke`      | Test runner (Rust-based, Jest-style API)             | `uv run tryke test`                            |
| `hypothesis` | Property-based testing                               | Used inside tryke tests via `@given`           |

## Core rules

1. Don't assume. Don't hide confusion. Surface tradeoffs.
2. Minimum code that solves the problem. Nothing speculative.
3. Touch only what you must. Clean up only your own mess.
4. Define success criteria. Loop until verified.

## Verification workflow

After any code change:

1. `uv run ruff check .` — must pass with zero errors
2. `uv run ruff format --check .` — must report no changes needed
3. `uv run zuban check src/` — must report zero diagnostics
4. `uv run tryke test` — all tests must pass

Do not present work as finished while any check fails.
