# Requirements Document

## Introduction

`aws-agent-toolkit-auth` is a Python command-line package that runs with `uvx`. It signs the user in to AWS IAM Identity Center for a named profile, waits for the sign-in to finish, and then starts the AWS MCP proxy against the AWS MCP endpoint. MCP clients such as Kiro use it as the command for an MCP server entry, so one command handles authentication and server startup.

The project layout, tooling, and configuration files are copied from `https://github.com/northwood-labs/tomlrt-cli`, with the exceptions listed in Requirement 7.

## Glossary

* **Launcher**: The `aws-agent-toolkit-auth` command-line program defined by this spec.
* **Profile**: The AWS CLI named profile passed with `--profile`.
* **Region**: The AWS Region passed with `--region`.
* **SSO_Login**: The command `aws sso login --profile <Profile>`.
* **MCP_Proxy**: The command `uvx mcp-proxy-for-aws@latest https://aws-mcp.us-east-1.api.aws/mcp`.
* **MCP_Endpoint**: The URL `https://aws-mcp.us-east-1.api.aws/mcp`.
* **Reference_Repo**: The repository `https://github.com/northwood-labs/tomlrt-cli`.
* **AWS_CLI**: The `aws` executable that provides `aws sso login`.
* **UVX**: The `uvx` executable from the `uv` package manager.

## Requirements

### Requirement 1: Command-line interface

**User Story:** As a developer, I want to pass the AWS profile and region as flags, so that I can use the Launcher with any profile without editing files.

#### Acceptance criteria

1. THE Launcher SHALL provide a required `--profile` option that accepts a Profile name.
2. THE Launcher SHALL provide an optional `--region` option that accepts a Region name.
3. WHEN `--region` is not provided, THE Launcher SHALL use `us-west-2` as the Region.
4. IF `--profile` is not provided, THEN THE Launcher SHALL exit with a non-zero exit code and print a usage message that names `--profile` as required.
5. IF `--profile` is provided with an empty value, THEN THE Launcher SHALL exit with a non-zero exit code and print a message stating that the Profile must not be empty.
6. WHEN `--help` is provided, THE Launcher SHALL print usage text describing `--profile` and `--region` and exit with code 0.
7. THE Launcher SHALL be invokable as `uvx aws-agent-toolkit-auth --profile <Profile>`.

### Requirement 2: AWS SSO sign-in

**User Story:** As a developer, I want the Launcher to sign me in to AWS first, so that the MCP server starts with valid credentials.

#### Acceptance criteria

1. WHEN the Launcher starts with a valid Profile, THE Launcher SHALL run SSO_Login with the given Profile before running MCP_Proxy.
2. WHEN SSO_Login is running, THE Launcher SHALL wait for SSO_Login to exit before running MCP_Proxy.
3. WHILE SSO_Login is running, THE Launcher SHALL leave the standard input, standard output, and standard error of SSO_Login connected to the terminal so that the user can see and follow the sign-in prompts.
4. WHEN SSO_Login runs, THE Launcher SHALL pass the Profile as a single argument value without shell interpretation.

### Requirement 3: Sign-in failure handling

**User Story:** As a developer, I want clear errors when sign-in fails, so that I can find and fix the cause quickly.

#### Acceptance criteria

1. IF SSO_Login exits with a non-zero exit code, THEN THE Launcher SHALL not run MCP_Proxy.
2. IF SSO_Login exits with a non-zero exit code, THEN THE Launcher SHALL exit with the same exit code.
3. IF SSO_Login exits with a non-zero exit code, THEN THE Launcher SHALL print an error message to standard error that names the Profile and the exit code.
4. IF SSO_Login exits with a non-zero exit code, THEN THE Launcher SHALL include in the error message a hint to check that the Profile exists in the AWS configuration and has SSO settings.
5. IF AWS_CLI is not found on the executable search path, THEN THE Launcher SHALL exit with a non-zero exit code and print an error message to standard error that states `aws` was not found.
6. IF SSO_Login is interrupted by the user, THEN THE Launcher SHALL exit with a non-zero exit code and not run MCP_Proxy.
7. THE Launcher SHALL print all error messages to standard error and not to standard output.
8. WHEN the Launcher starts with valid arguments, THE Launcher SHALL check that AWS_CLI and UVX are both found on the executable search path before running SSO_Login.
9. IF AWS_CLI, UVX, or both are not found, THEN THE Launcher SHALL not run SSO_Login and not run MCP_Proxy.
10. IF AWS_CLI, UVX, or both are not found, THEN THE Launcher SHALL name every missing executable in a single error message.
11. IF AWS_CLI, UVX, or both are not found, THEN THE Launcher SHALL include in the error message a Homebrew command that installs every missing dependency: `awscli` for AWS_CLI and `uv` for UVX.

### Requirement 4: MCP proxy startup

**User Story:** As a developer, I want the AWS MCP proxy to start with my profile and region, so that my MCP client can use the AWS MCP server.

#### Acceptance criteria

1. WHEN SSO_Login exits with code 0, THE Launcher SHALL run MCP_Proxy.
2. WHEN MCP_Proxy runs, THE Launcher SHALL set the environment variable `AWS_PROFILE` to the Profile.
3. WHEN MCP_Proxy runs, THE Launcher SHALL set the environment variable `AWS_REGION` to the Region.
4. WHEN MCP_Proxy runs, THE Launcher SHALL pass all other environment variables of the Launcher process through unchanged.
5. THE Launcher SHALL pass MCP_Endpoint as the only argument to `mcp-proxy-for-aws@latest`.
6. WHEN MCP_Proxy runs, THE Launcher SHALL replace its own process with MCP_Proxy so that standard input, standard output, signals, and the exit code pass directly between the MCP client and MCP_Proxy.
7. IF UVX is not found on the executable search path, THEN THE Launcher SHALL exit with a non-zero exit code and print an error message to standard error that states `uvx` was not found.
8. IF replacing the process with MCP_Proxy fails, THEN THE Launcher SHALL exit with a non-zero exit code and print an error message to standard error that includes the operating system error.

### Requirement 5: Standard output hygiene

**User Story:** As an MCP client user, I want the Launcher to keep the MCP stdio channel clean, so that the client can parse protocol messages.

#### Acceptance criteria

1. THE Launcher SHALL write its own diagnostic and progress messages to standard error and not to standard output.
2. WHEN MCP_Proxy runs, THE Launcher SHALL not write any output to standard output before replacing its process.

### Requirement 6: Packaging and distribution

**User Story:** As a maintainer, I want the package to build and install like the Reference_Repo, so that it works with `uvx` and shares the same tooling.

#### Acceptance criteria

1. THE Launcher SHALL be packaged with `pyproject.toml` using the `uv_build` build backend and a `src/` layout whose import package is `aws_agent_toolkit_auth`.
2. THE Launcher SHALL declare a `[project.scripts]` entry named `aws-agent-toolkit-auth` that points to the Launcher `main` function.
3. THE Launcher SHALL declare a minimum Python version of 3.12 or higher that matches the Reference_Repo.
4. THE Launcher SHALL ship a `py.typed` marker file.
5. THE Launcher SHALL use only the Python standard library at runtime.
6. THE Launcher SHALL declare the MIT license and the same author metadata as the Reference_Repo.

### Requirement 7: Project structure and configuration

**User Story:** As a maintainer, I want the same repository structure and configuration as the Reference_Repo, so that tooling, linting, and CI behave consistently across projects.

#### Acceptance criteria

1. THE Launcher repository SHALL contain the configuration, tooling, and documentation files of the Reference_Repo, adapted to the Launcher name, with these exceptions: files under `.kiro/`, `src/tomlrt_cli/`, `tests/`, `docs/`, `CHANGELOG.md`, `uv.lock`, `package-lock.json`, and `.repo-config.lock`.
2. THE Launcher repository SHALL contain the `.vscode/` directory copied from the Reference_Repo.
3. THE Launcher repository SHALL contain the `.kirograph/` directory copied from the Reference_Repo.
4. THE Launcher repository SHALL not copy the contents of the Reference_Repo `.kiro/` directory.
5. WHEN a copied file contains the string `tomlrt-cli`, `tomlrt_cli`, or `tomlrt`, THE Launcher repository SHALL replace it with the Launcher equivalent.
6. THE Launcher repository SHALL contain a `README.md` that documents installation, the `--profile` and `--region` options, and an example MCP client configuration that uses `uvx`.
7. THE Launcher repository SHALL contain an `AGENTS.md` that describes the Launcher purpose, layout, and development commands.
8. THE Launcher repository SHALL contain a `uv.lock` file generated by `uv lock`.

### Requirement 8: Automated tests

**User Story:** As a maintainer, I want automated tests for the Launcher, so that I can change it with confidence.

#### Acceptance criteria

1. THE Launcher repository SHALL contain tests that run with the test runner used by the Reference_Repo.
2. THE tests SHALL replace process execution with a test double, so that no real `aws` or `uvx` command runs.
3. THE tests SHALL verify that SSO_Login receives the Profile and that MCP_Proxy runs only after SSO_Login exits with code 0.
4. THE tests SHALL verify that a non-zero SSO_Login exit code prevents MCP_Proxy from running and is returned as the Launcher exit code.
5. THE tests SHALL verify the default Region and an overridden Region.
6. THE tests SHALL verify that a missing `aws` executable, a missing `uvx` executable, and both missing each prevent SSO_Login and MCP_Proxy from running, and that the error message names every missing executable and the matching Homebrew command.
