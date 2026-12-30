# Design Document

## Overview

`aws-agent-toolkit-auth` is a small Python package with one console script. It runs `aws sso login --profile <profile>`, waits for it to finish, and then replaces its own process with `uvx mcp-proxy-for-aws@latest https://aws-mcp.us-east-1.api.aws/mcp`, with `AWS_PROFILE` and `AWS_REGION` set.

Key decisions:

* **Standard library only.** The package needs `argparse`, `os`, `shutil`, `subprocess`, and `sys`. This satisfies Requirement 6.5 and keeps `uvx` start-up fast.
* **`subprocess.run` for sign-in, `os.execvpe` for the proxy.** Sign-in must finish before the proxy starts and must keep the terminal attached, so a child process fits. The proxy speaks MCP over stdio with the client, so the Launcher replaces itself with it. That removes the Launcher from the stdio path and passes signals and the exit code straight through (Requirements 4.6 and 5).
* **Argument lists, no shell.** Every command is a Python list, so a profile name containing spaces or shell metacharacters stays one argument (Requirement 2.4).
* **Validate dependencies first with `shutil.which`.** Before running anything, the Launcher checks that both `aws` and `uvx` are on `PATH`. If either or both are missing, it prints one error that names every missing executable and gives a single Homebrew command that installs them, then exits without running sign-in or the proxy (Requirements 3.5, 3.8 to 3.11, and 4.7). The user never completes a browser sign-in only to fail on a missing `uvx`.
* **All Launcher output goes to standard error.** The MCP stdio channel stays clean (Requirement 5).
* **Project layout copied from the Reference_Repo.** The repository copies the `tomlrt-cli` tooling and configuration, renamed, plus `.vscode/` and `.kirograph/`, and excludes `.kiro/` (Requirement 7).

## Architecture

```mermaid
flowchart TD
  A[main argv] --> B[parse_args: --profile, --region]
  B -->|invalid| X1[argparse usage error, exit 2]
  B --> C{aws and uvx both on PATH?}
  C -->|one or both missing| X2[stderr message naming all missing plus brew install command, exit 127]
  C --> D[subprocess.run aws sso login --profile P]
  D -->|KeyboardInterrupt| X3[stderr message, exit 130]
  D -->|non-zero| X4[stderr message with profile and code, exit same code]
  D -->|exit 0| E[build env: parent env + AWS_PROFILE + AWS_REGION]
  E --> F[os.execvpe uvx mcp-proxy-for-aws@latest endpoint]
  F -->|OSError| X5[stderr message, exit 126]
  F -->|success| G[process replaced by MCP proxy]
```

The Launcher is a single module with private helpers and one public entry point, matching the Reference_Repo's `cli.py` layout (private functions first, then public functions).

Repository layout after copying and renaming:

```text
aws-agent-toolkit-auth/
├── .kirograph/                  copied from Reference_Repo
├── .vscode/                     copied from Reference_Repo
├── .github/                     workflows, issue templates, dependabot (renamed)
├── .config-manager.d/           copied and renamed
├── scripts/, tools/             copied and renamed
├── src/aws_agent_toolkit_auth/
│   ├── __init__.py
│   ├── cli.py
│   └── py.typed
├── tests/test_cli.py
├── pyproject.toml, ruff.toml, Taskfile.dist.yml, hk.pkl, ...
├── AGENTS.md, README.md, LICENSE
└── uv.lock                      generated with uv lock
```

Files not copied: `.kiro/`, `src/tomlrt_cli/`, `tests/`, `docs/`, `CHANGELOG.md`, `uv.lock`, `package-lock.json`, `.repo-config.lock`. The `.kiro/specs/` directory in this workspace holds this spec and stays.

## Components and interfaces

All code lives in `src/aws_agent_toolkit_auth/cli.py`.

### Constants

```python
MCP_ENDPOINT = "https://aws-mcp.us-east-1.api.aws/mcp"
PROXY_PACKAGE = "mcp-proxy-for-aws@latest"
DEFAULT_REGION = "us-west-2"
BREW_FORMULAE = {"aws": "awscli", "uvx": "uv"}
```

### Private functions

| Function                                                                           | Purpose                                                                                                                           |
|------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------|
| `_non_empty(value: str) -> str`                                                    | `argparse` type function. Raises `argparse.ArgumentTypeError` for an empty value (Requirement 1.5).                               |
| `_build_parser() -> argparse.ArgumentParser`                                       | Defines `--profile` (required, `_non_empty`), `--region` (default `DEFAULT_REGION`), `-V/--version`, and `--help`.                |
| `_login_command(aws: str, profile: str) -> list[str]`                              | Returns `[aws, "sso", "login", "--profile", profile]`.                                                                            |
| `_proxy_command(uvx: str) -> list[str]`                                            | Returns `[uvx, PROXY_PACKAGE, MCP_ENDPOINT]`.                                                                                     |
| `_proxy_env(base: Mapping[str, str], profile: str, region: str) -> dict[str, str]` | Returns a copy of `base` with `AWS_PROFILE` and `AWS_REGION` set.                                                                 |
| `_find_missing() -> list[str]`                                                     | Returns the names from `("aws", "uvx")` for which `shutil.which` returns `None`, in that order.                                   |
| `_missing_message(missing: list[str]) -> str`                                      | Builds the single error message naming every missing executable and the command `brew install <formulae>`, using `BREW_FORMULAE`. |
| `_error(message: str) -> None`                                                     | Writes `aws-agent-toolkit-auth: <message>` to standard error.                                                                     |
| `_exit_code(returncode: int) -> int`                                               | Maps a child return code to a Launcher exit code. A negative code (child killed by signal N) becomes `128 + N`.                   |

### Public function

```python
def main(argv: Sequence[str] | None = None) -> int:
    ...
```

Behavior, in order:

1. Parse `argv` (default `sys.argv[1:]`). `argparse` prints usage to standard error and exits with code 2 for a missing or empty `--profile`.
2. Call `_find_missing()`. If the list is not empty, print `_missing_message(...)` and return 127 without running anything. Otherwise keep the resolved paths from `shutil.which` for the next steps.
3. Run `_login_command(...)` with `subprocess.run(cmd, check=False)`. Leave `stdin`, `stdout`, and `stderr` unset so they inherit the terminal. Never pass `shell=True`.
4. On `KeyboardInterrupt`, print a message and return 130. On a non-zero return code, print a message naming the profile and exit code plus the configuration hint, then return `_exit_code(returncode)`.
5. Print nothing to standard output. Build the environment with `_proxy_env(os.environ, ...)` and call `os.execvpe(uvx, _proxy_command(uvx), env)`.
6. If `os.execvpe` raises `OSError`, print the error and return 126. On success, `os.execvpe` does not return.

The `[project.scripts]` entry `aws-agent-toolkit-auth = "aws_agent_toolkit_auth.cli:main"` makes the console script call `sys.exit(main())`.

### Error messages

| Case                | Message (on standard error)                                                                                                                                                              | Exit code     |
|---------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------|
| `aws` missing       | `aws-agent-toolkit-auth: required command not found on PATH: aws. Install it with Homebrew: brew install awscli`                                                                         | 127           |
| `uvx` missing       | `aws-agent-toolkit-auth: required command not found on PATH: uvx. Install it with Homebrew: brew install uv`                                                                             | 127           |
| Both missing        | `aws-agent-toolkit-auth: required commands not found on PATH: aws, uvx. Install them with Homebrew: brew install awscli uv`                                                              | 127           |
| Sign-in failed      | `aws-agent-toolkit-auth: 'aws sso login --profile <P>' failed with exit code <N>. Check that profile '<P>' exists in ~/.aws/config and has SSO settings (sso_session or sso_start_url).` | same as login |
| Sign-in interrupted | `aws-agent-toolkit-auth: sign-in for profile '<P>' was interrupted.`                                                                                                                     | 130           |
| Proxy exec failed   | `aws-agent-toolkit-auth: could not start the MCP proxy: <OSError text>`                                                                                                                  | 126           |

## Data models

The Launcher has no persistent data. Its only structured input is the parsed argument namespace:

| Field     | Type  | Source                           | Constraint                                |
|-----------|-------|----------------------------------|-------------------------------------------|
| `profile` | `str` | `--profile` (required)           | Non-empty                                 |
| `region`  | `str` | `--region` (default `us-west-2`) | None beyond being a string; AWS validates |

## Error handling

* **Invalid arguments.** `argparse` handles them and exits with code 2 (Requirements 1.4 and 1.5).
* **Missing executables.** `_find_missing()` runs before any command, so a missing `aws`, a missing `uvx`, or both produce one message with the Homebrew install command, and nothing else runs (Requirements 3.5, 3.8 to 3.11, and 4.7).
* **Sign-in failure or interrupt.** The Launcher never reaches the exec call (Requirements 3.1 to 3.4 and 3.6).
* **Exec failure.** `OSError` is caught and reported (Requirement 4.8).
* **Standard output.** No code path writes to standard output, except `argparse` for `--help` and `--version`, which exit before any MCP traffic (Requirements 1.6 and 5).

## Testing strategy

The Reference_Repo uses `tryke` for tests, `hypothesis` for property tests, `ruff` for linting, and `zuban` for type checking. This project uses the same.

* **Test doubles.** Tests patch `aws_agent_toolkit_auth.cli.shutil.which`, `aws_agent_toolkit_auth.cli.subprocess.run`, and `aws_agent_toolkit_auth.cli.os.execvpe` with `unittest.mock`. No real `aws` or `uvx` runs (Requirement 8.2). Tests capture standard output and standard error with `contextlib.redirect_stdout` and `redirect_stderr`.
* **Property tests** (`hypothesis`, at least 100 examples each) cover the properties below. Generated profile values exclude the NUL character, which cannot appear in an argument vector, and tests pass them as `--profile=<value>` so a value starting with `-` is not read as a flag.
* **Example tests** cover: the default region, a missing `--profile`, an empty `--profile`, `--help` output, inherited standard streams for sign-in, the exact proxy command, `KeyboardInterrupt` during sign-in, and `OSError` from exec.
* **Smoke checks** (not unit tests) cover packaging and repository structure, with `uv build`, `uv run aws-agent-toolkit-auth --help`, `uv run ruff check`, `uv run zuban check`, and a check that the entry point resolves under `uvx --from . aws-agent-toolkit-auth --help` (Requirements 1.7 and 6).
* **Documentation and configuration** (Requirements 7) are verified by reviewing the file list against the Reference_Repo and by running the copied lint tasks.

## Correctness properties

A property is a statement that holds for every valid input. Each property below is checked by one `hypothesis` test.

### Property 1: Arguments round-trip through the parser

For any non-empty profile string and any region string, parsing `["--profile=<profile>", "--region=<region>"]` yields a namespace whose `profile` equals the given profile and whose `region` equals the given region.

**Validates: Requirements 1.1, 1.2.**

### Property 2: Sign-in runs first, with the profile as one argument, and the proxy runs only after it

For any non-empty profile string and any region string, when `aws` and `uvx` are found and sign-in exits with code 0, the recorded calls are, in order, exactly one `subprocess.run` call with the argument list `[aws, "sso", "login", "--profile", profile]` (no shell, no redirected standard streams), followed by exactly one `os.execvpe` call.

**Validates: Requirements 2.1, 2.2, 2.4, 4.1.**

### Property 3: A failed sign-in stops the launcher and preserves the exit code

For any profile and any sign-in exit code greater than 0, `main` returns that exit code and `os.execvpe` is never called.

**Validates: Requirements 3.1, 3.2.**

### Property 4: Failure messages name the profile and code, and use only standard error

For any profile and any sign-in exit code greater than 0, standard error contains the profile and the decimal exit code, and standard output is empty.

**Validates: Requirements 3.3, 3.7, 5.1.**

### Property 5: The proxy environment is the parent environment with exactly two overrides

For any parent environment mapping, profile, and region, the environment passed to `os.execvpe` equals the parent environment with `AWS_PROFILE` set to the profile and `AWS_REGION` set to the region, and no other key changed, added, or removed.

**Validates: Requirements 4.2, 4.3, 4.4.**

### Property 6: Nothing is written to standard output before the proxy starts

For any profile and region, when sign-in succeeds, standard output is empty at the time `os.execvpe` is called.

**Validates: Requirements 5.2.**

### Property 7: Missing dependencies stop everything and are all reported

For any non-empty subset of `{aws, uvx}` that `shutil.which` cannot find, `main` returns 127, neither `subprocess.run` nor `os.execvpe` is called, standard output is empty, and standard error names every missing executable and contains `brew install` followed by the Homebrew formula for each missing executable (`awscli` for `aws`, `uv` for `uvx`).

**Validates: Requirements 3.5, 3.8, 3.9, 3.10, 3.11, 4.7.**

## Requirement coverage

| Requirement   | Covered by                                                     |
|---------------|----------------------------------------------------------------|
| 1.1, 1.2      | Property 1                                                     |
| 1.3 to 1.6    | Example tests                                                  |
| 1.7           | Smoke check with `uvx --from .`                                |
| 2.1, 2.2      | Property 2                                                     |
| 2.3           | Example test asserting no stream arguments to `subprocess.run` |
| 2.4           | Property 2                                                     |
| 3.1, 3.2      | Property 3                                                     |
| 3.3           | Property 4                                                     |
| 3.4, 3.6      | Example tests                                                  |
| 3.5           | Property 7                                                     |
| 3.7           | Property 4                                                     |
| 3.8 to 3.11   | Property 7                                                     |
| 4.1           | Property 2                                                     |
| 4.2 to 4.4    | Property 5                                                     |
| 4.5, 4.6, 4.8 | Example tests                                                  |
| 4.7           | Property 7                                                     |
| 5.1           | Property 4                                                     |
| 5.2           | Property 6                                                     |
| 6.1 to 6.6    | Smoke checks on `pyproject.toml` and the built wheel           |
| 7.1 to 7.8    | File review and the copied lint tasks                          |
| 8.1 to 8.6    | The test suite described above                                 |
