# Requirements Document

## Introduction

When the Launcher has to re-establish an AWS SSO session, it runs `aws sso login` and then starts the MCP proxy. This feature makes the Launcher wait one second after the sign-in process completes and before it starts the MCP proxy. The delay applies only when the Launcher actually runs the sign-in process.

## Glossary

* **Launcher**: The `aws-agent-toolkit-auth` command-line program implemented in `cli.py`.
* **Sign_In_Process**: The `aws sso login --profile <profile>` child process started by the Launcher.
* **MCP_Proxy**: The `uvx mcp-proxy-for-aws@latest` process that the Launcher starts by replacing itself.
* **SSO_Cache**: The AWS SSO token cache file that the Launcher checks to decide whether sign-in is needed.
* **Post_Login_Delay**: A wait of 1 second.

## Requirements

### Requirement 1: Delay after successful sign-in

**User Story:** As a developer, I want the Launcher to pause briefly after AWS SSO sign-in completes, so that the new session credentials are settled before the MCP proxy starts.

#### Acceptance criteria

1. WHEN the Sign_In_Process exits with return code 0, THE Launcher SHALL wait for the Post_Login_Delay before starting the MCP_Proxy.
2. THE Launcher SHALL define the Post_Login_Delay as 1 second.
3. WHEN the Sign_In_Process exits with return code 0, THE Launcher SHALL begin the Post_Login_Delay only after the Sign_In_Process has exited.

### Requirement 2: No delay when already signed in

**User Story:** As a developer, I want startup to stay fast when I am already signed in, so that I do not wait for no reason.

#### Acceptance criteria

1. WHILE the SSO_Cache is valid for the profile, THE Launcher SHALL start the MCP_Proxy without a Post_Login_Delay.

### Requirement 3: No delay when sign-in fails

**User Story:** As a developer, I want failed sign-ins to report immediately, so that I am not delayed when the proxy will not start.

#### Acceptance criteria

1. IF the Sign_In_Process exits with a non-zero return code, THEN THE Launcher SHALL exit with the mapped return code without a Post_Login_Delay and without starting the MCP_Proxy.
2. IF the Sign_In_Process is interrupted by the user, THEN THE Launcher SHALL exit with code 130 without a Post_Login_Delay and without starting the MCP_Proxy.

### Requirement 4: Interruptible delay

**User Story:** As a developer, I want to be able to cancel during the wait, so that the Launcher does not ignore Ctrl-C.

#### Acceptance criteria

1. IF the user interrupts the Launcher during the Post_Login_Delay, THEN THE Launcher SHALL exit with code 130 without starting the MCP_Proxy.
