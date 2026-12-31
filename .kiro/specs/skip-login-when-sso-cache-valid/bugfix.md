# Bugfix Requirements Document

## Introduction

The launcher always runs `aws sso login --profile <profile>` before starting the MCP proxy. AWS CLI v2 caches the SSO token on disk under `~/.aws/sso/cache/` in a JSON file that holds an `expiresAt` timestamp. When that token is still valid, the launcher forces an unnecessary browser sign-in. The launcher should look up the cache file for the profile's SSO session, read its expiration time, and run `aws sso login` only when the cache is absent or expired.

## Bug analysis

### Current behavior (Defect)

The launcher runs `aws sso login` on every start, regardless of whether a valid cached SSO token exists.

1.1 WHEN the profile uses an `sso_session` and the cache file for that session exists with an `expiresAt` in the future THEN the system runs `aws sso login` anyway
1.2 WHEN the profile uses legacy settings (`sso_start_url` without `sso_session`) and the cache file for that start URL exists with an `expiresAt` in the future THEN the system runs `aws sso login` anyway

### Expected behavior (Correct)

The launcher decides whether to sign in by inspecting the cache file for the profile's SSO session or start URL.

2.1 WHEN the cache file for the profile's SSO session or start URL exists and its `expiresAt` is later than the current time THEN the system SHALL skip `aws sso login` and start the MCP proxy
2.2 WHEN the cache file for the profile's SSO session or start URL does not exist THEN the system SHALL run `aws sso login` and then start the MCP proxy
2.3 WHEN the `expiresAt` in the cache file is equal to or earlier than the current time THEN the system SHALL run `aws sso login` and then start the MCP proxy
2.4 WHEN the cache file cannot be read, is not valid JSON, lacks `expiresAt`, or has an `expiresAt` that cannot be parsed THEN the system SHALL treat the cache as absent and run `aws sso login`
2.5 WHEN the profile cannot be resolved to an SSO session name or start URL (missing config file, missing profile, or no SSO settings) THEN the system SHALL run `aws sso login` so that the AWS CLI reports the configuration problem
2.6 WHEN the profile defines both `sso_session` and `sso_start_url` THEN the system SHALL locate the cache file using the `sso_session` name
2.7 WHEN the cache file is located THEN the system SHALL name it by the SHA-1 hex digest of the SSO session name (or of the start URL for legacy profiles), with a `.json` extension, inside the SSO cache directory

### Unchanged behavior (Regression prevention)

3.1 WHEN `aws sso login` runs and exits non-zero THEN the system SHALL CONTINUE TO skip the proxy, print the existing hint on standard error, and return the login exit code
3.2 WHEN the user interrupts `aws sso login` THEN the system SHALL CONTINUE TO return 130 and skip the proxy
3.3 WHEN `aws` or `uvx` is not on PATH THEN the system SHALL CONTINUE TO print the Homebrew install message and return 127 before any cache check or sign-in
3.4 WHEN `--profile` is missing or empty, or `--help` or `--version` is passed THEN the system SHALL CONTINUE TO behave as it does today
3.5 WHEN the proxy starts, whether or not sign-in ran, THEN the system SHALL CONTINUE TO replace the process with `uvx mcp-proxy-for-aws@latest <endpoint>` with `AWS_PROFILE` and `AWS_REGION` set, and write nothing to standard output
3.6 WHEN `aws sso login` runs THEN the system SHALL CONTINUE TO invoke it without a shell and without redirecting standard input, output, or error
3.7 WHEN starting the proxy raises `OSError` THEN the system SHALL CONTINUE TO return 126 and report the error
