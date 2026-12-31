# AWS Agent Toolkit Auth

`aws-agent-toolkit-auth` signs you in to AWS IAM Identity Center and then starts the AWS MCP proxy, all from one command. Point your MCP client at it once, and every time the client starts the server you get a fresh AWS sign-in followed by a running connection to the AWS MCP endpoint. There is no separate login step to remember and no expired-credentials surprise in the middle of a session.

## Prerequisites

You need the AWS CLI and `uv` on your `PATH`. On macOS, install both with Homebrew:

```bash
brew install awscli uv
```

You also need an AWS CLI profile that is configured for IAM Identity Center (SSO). The profile must exist in `~/.aws/config` and have SSO settings such as `sso_session` or `sso_start_url`.

→ [AWS SSO Manager](https://github.com/northwood-labs/aws-sso-manager) makes managing AWS Identity Center credentials _significantly_ easier.

## Installation

There is nothing to install. `uvx` downloads and runs the package on demand:

```bash
uvx aws-agent-toolkit-auth --profile <profile>
```

## Usage

The command runs `aws sso login --profile <profile>`, waits for you to finish signing in, and then replaces itself with `uvx mcp-proxy-for-aws@latest https://aws-mcp.us-east-1.api.aws/mcp`. The proxy runs with `AWS_PROFILE` and `AWS_REGION` set from your options. All other environment variables pass through unchanged. The sign-in step is skipped while the cached IAM Identity Center token for the profile is still valid.

### Options

| Option            | Required | Default     | Description                                                                |
|-------------------|----------|-------------|----------------------------------------------------------------------------|
| `--profile NAME`  | Yes      | None        | The AWS CLI named profile to sign in with. Must not be empty.              |
| `--region REGION` | No       | `us-west-2` | The AWS Region that the proxy uses. Exported to the proxy as `AWS_REGION`. |
| `-V`, `--version` | No       | None        | Print the version and exit.                                                |
| `-h`, `--help`    | No       | None        | Print usage and exit.                                                      |

### Choose a different region

```bash
uvx aws-agent-toolkit-auth --profile my-profile --region us-east-1
```

### Example MCP client configuration

Add the launcher as the command for an MCP server entry. This example uses the JSON format shared by Kiro and most other MCP clients (for Kiro, the user-level file is `~/.kiro/settings/mcp.json`):

```json
{
  "mcpServers": {
    "aws-agent-toolkit": {
      "command": "uvx",
      "args": [
        "aws-agent-toolkit-auth",
        "--profile",
        "my-profile"
      ]
    }
  }
}
```

To use another region, add `"--region"` and the Region name to `args`:

```json
{
  "mcpServers": {
    "aws-agent-toolkit": {
      "command": "uvx",
      "args": [
        "aws-agent-toolkit-auth",
        "--profile",
        "my-profile",
        "--region",
        "us-east-1"
      ]
    }
  }
}
```

## Troubleshooting

### Required command not found on PATH

The launcher checks for `aws` and `uvx` before it does anything else, and it names every command that is missing. Install them with `brew install awscli uv`. If you installed them already, make sure the directory that holds them is on the `PATH` that your MCP client uses, which can differ from your terminal's `PATH`.

### Sign-in failed with an exit code

The message names the profile and the exit code from `aws sso login`, and the launcher exits with that same code. Check that the profile exists in `~/.aws/config` and has SSO settings. Then run `aws sso login --profile <profile>` yourself to see the full AWS CLI output.

### Sign-in was interrupted

You stopped the sign-in before it finished, so the proxy was not started. Start the command again and complete the browser prompt.

### Usage error about `--profile`

`--profile` is required and must have a value. Pass it as `--profile my-profile`.

### Could not start the MCP proxy

The message includes the operating system error. Confirm that `uvx` runs on its own with `uvx --version`.

All launcher messages go to `stderr`, so they never mix with the MCP protocol traffic on standard output.
