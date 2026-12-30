# Implementation Plan

## Overview

Build the `aws-agent-toolkit-auth` Python package in this workspace. First copy and rename the project scaffolding from `https://github.com/northwood-labs/tomlrt-cli`, then implement the Launcher in `src/aws_agent_toolkit_auth/cli.py`, then add tests and documentation. The implementation language is Python 3.12 or later, using only the standard library at runtime.

## Tasks

* [x] 1. Scaffold the repository from the Reference_Repo
  * [x] 1.1 Copy the configuration, tooling, and workflow files and rename them
    * Copy these from `northwood-labs/tomlrt-cli`: `.config-manager.d/`, `.github/`, `scripts/`, `tools/`, and the root files `.dcignore`, `.depgen.toml`, `.editorconfig`, `.editorconfig-checker.json`, `.git-blame-ignore-revs`, `.gitattributes`, `.gitignore`, `.gommit.toml`, `.mailmap`, `.pinact.yaml`, `.python-version`, `.rumdl.toml`, `.shellcheckrc`, `.shuck.toml`, `.taplo.toml`, `.trivyignore`, `.trivyignore.yaml`, `.yamlfmt.yml`, `AGENTS.md`, `CONTRIBUTORS`, `LICENSE`, `Makefile`, `README.md`, `Taskfile.dist.yml`, `cliff.toml`, `depgen.toml`, `ecrc.toml`, `hk.pkl`, `lychee.toml`, `osv-scanner.toml`, `package.json`, `ruff.toml`, `trivy-license.yaml`, `trivy-vuln.yaml`
    * Do not copy `.kiro/`, `src/tomlrt_cli/`, `tests/`, `docs/`, `CHANGELOG.md`, `uv.lock`, `package-lock.json`, or `.repo-config.lock`
    * Replace `tomlrt-cli`, `tomlrt_cli`, and `tomlrt` with `aws-agent-toolkit-auth` or `aws_agent_toolkit_auth` in every copied file, and remove references to `tomlrt` behavior such as TOML editing text and keywords
    * Fetch files with `gh api repos/northwood-labs/tomlrt-cli/contents/<path>` and do not overwrite anything under `.kiro/specs/`
    * _Requirements: 7.1, 7.5_
  * [x] 1.2 Copy `.vscode/` and `.kirograph/` and rename
    * Copy the whole `.vscode/` and `.kirograph/` directories from the Reference_Repo
    * Apply the same rename as task 1.1
    * Do not copy the Reference_Repo's `.kiro/` directory
    * _Requirements: 7.2, 7.3, 7.4, 7.5_
  * [x] 1.3 Write `pyproject.toml` and the package skeleton
    * Base `pyproject.toml` on the Reference_Repo file: name `aws-agent-toolkit-auth`, `requires-python = ">=3.12"`, MIT license, same author, `dependencies = []`, `uv_build` backend, and the same dev dependency group, `ruff`, and `tryke` settings
    * Add `[project.scripts]` with `aws-agent-toolkit-auth = "aws_agent_toolkit_auth.cli:main"`
    * Update project URLs, keywords, and description to match this project
    * Create `src/aws_agent_toolkit_auth/__init__.py` and an empty `src/aws_agent_toolkit_auth/py.typed`
    * _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_
  * [x] 1.4 Generate the lock file and install dev dependencies
    * Run `uv lock` and `uv sync`
    * Confirm that `uv build` succeeds
    * _Requirements: 7.8_

* [x] 2. Implement the Launcher in `src/aws_agent_toolkit_auth/cli.py`
  * [x] 2.1 Add constants, the argument parser, and the error helpers
    * Define `MCP_ENDPOINT`, `PROXY_PACKAGE`, `DEFAULT_REGION`, and `BREW_FORMULAE`
    * Implement `_non_empty`, `_build_parser` (required `--profile`, `--region` defaulting to `us-west-2`, `-V/--version`), `_error`, and `_exit_code`
    * Follow the Reference_Repo module layout: module docstring, private functions section, then public functions section
    * _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 3.7, 5.1_
  * [x] 2.2 Add the dependency check
    * Implement `_find_missing` and `_missing_message` so that one message names every missing executable and the matching `brew install` command
    * _Requirements: 3.5, 3.8, 3.9, 3.10, 3.11, 4.7_
  * [x] 2.3 Implement the command builders and `main`
    * Implement `_login_command`, `_proxy_command`, and `_proxy_env`
    * Implement `main(argv=None) -> int` in the order given in the design: parse, check dependencies, run sign-in with `subprocess.run` (no shell, inherited streams), handle `KeyboardInterrupt` and non-zero exit codes, then `os.execvpe` with the merged environment and handle `OSError`
    * Write no output to standard output
    * _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 3.6, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.8, 5.1, 5.2_

* [x] 3. Checkpoint: implementation compiles and lints
  * Run `uv run ruff check` and `uv run zuban check`, and run `uv run aws-agent-toolkit-auth --help`
  * Ensure all checks pass, and ask the user if questions arise

* [x] 4. Write the automated tests
  * [x] 4.1 Create the test helpers and example tests
    * Create `tests/_helpers.py` with a function that runs `main` with patched `shutil.which`, `subprocess.run`, and `os.execvpe`, and captures standard output and standard error and the recorded calls
    * Create `tests/test_cli.py` with example tests for: the default region, a missing `--profile`, an empty `--profile`, `--help` output, sign-in called without stream arguments, the exact proxy command and endpoint, the sign-in failure hint, `KeyboardInterrupt` during sign-in, and `OSError` from exec
    * _Requirements: 1.3, 1.4, 1.5, 1.6, 2.3, 3.4, 3.6, 4.5, 4.6, 4.8, 8.1, 8.2_
  * [x] 4.2 Write property test for argument round-trip
    * **Property 1: Arguments round-trip through the parser**
    * File: `tests/test_prop_parse.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 1.1, 1.2**
  * [x] 4.3 Write property test for sign-in ordering and argument form
    * **Property 2: Sign-in runs first, with the profile as one argument, and the proxy runs only after it**
    * File: `tests/test_prop_order.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 2.1, 2.2, 2.4, 4.1**
  * [x] 4.4 Write property test for failed sign-in
    * **Property 3: A failed sign-in stops the Launcher and preserves the exit code**
    * File: `tests/test_prop_login_failure.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 3.1, 3.2**
  * [x] 4.5 Write property test for failure messages
    * **Property 4: Failure messages name the profile and code, and use only standard error**
    * File: `tests/test_prop_messages.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 3.3, 3.7, 5.1**
  * [x] 4.6 Write property test for the proxy environment
    * **Property 5: The proxy environment is the parent environment with exactly two overrides**
    * File: `tests/test_prop_env.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 4.2, 4.3, 4.4**
  * [x] 4.7 Write property test for silent standard output
    * **Property 6: Nothing is written to standard output before the proxy starts**
    * File: `tests/test_prop_stdout.py`, `hypothesis`, at least 100 examples
    * **Validates: Requirements 5.2**
  * [x] 4.8 Write property test for missing dependencies
    * **Property 7: Missing dependencies stop everything and are all reported**
    * File: `tests/test_prop_missing.py`, `hypothesis`, generate every non-empty subset of `{aws, uvx}`, at least 100 examples
    * **Validates: Requirements 3.5, 3.8, 3.9, 3.10, 3.11, 4.7**

* [x] 5. Write the documentation
  * [x] 5.1 Write `README.md`
    * Follow the Reference_Repo README layout and the `root-level-readme` guidance
    * Document installation, the `--profile` and `--region` options, the Homebrew prerequisites, and an example MCP client configuration that runs `uvx aws-agent-toolkit-auth --profile <profile>`
    * Keep it user-facing only
    * _Requirements: 7.6_
  * [x] 5.2 Write `AGENTS.md`
    * Describe the Launcher purpose, repository layout, and development commands (`uv sync`, `uv run tryke test`, `uv run ruff check`, `uv run zuban check`)
    * _Requirements: 7.7_

* [x] 6. Final checkpoint: full verification
  * Run `uv run tryke test`, `uv run ruff check`, `uv run zuban check`, `uv build`, and `uv run aws-agent-toolkit-auth --help`
  * Run the copied Markdown, TOML, and YAML lint tasks that the Reference_Repo provides
  * Ensure all checks pass, and ask the user if questions arise
  * _Requirements: 1.7, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.8, 8.1_

## Notes

* All implementation tasks produce Python 3.12 code that depends only on the standard library at runtime. Development dependencies match the Reference_Repo.
* Tests never run a real `aws` or `uvx` command.
* Each property test lives in its own module so that tasks 4.2 to 4.8 can run in parallel.

## Task dependency graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["1.4"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["2.2"] },
    { "id": 4, "tasks": ["2.3"] },
    { "id": 5, "tasks": ["3"] },
    { "id": 6, "tasks": ["4.1", "5.1", "5.2"] },
    { "id": 7, "tasks": ["4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8"] },
    { "id": 8, "tasks": ["6"] }
  ]
}
```
