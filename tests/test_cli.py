"""
Example tests for the launcher. No real `aws` or `uvx` runs.
"""

from tryke import expect, test

from aws_agent_toolkit_auth.cli import DEFAULT_REGION, MCP_ENDPOINT, PROXY_PACKAGE
from tests._helpers import DEFAULT_PATHS, run_main

AWS = DEFAULT_PATHS["aws"]
UVX = DEFAULT_PATHS["uvx"]


@test(name="default region is us-west-2 when --region is omitted")
def default_region() -> None:
    result = run_main(["--profile", "dev"])
    expect(DEFAULT_REGION).to_equal("us-west-2")
    expect(result.exec_calls).to_have_length(1).fatal()
    env = result.exec_calls[0][2]
    expect(env["AWS_REGION"]).to_equal("us-west-2")
    expect(env["AWS_PROFILE"]).to_equal("dev")


@test(name="--region overrides the default")
def region_override() -> None:
    result = run_main(["--profile", "dev", "--region", "eu-west-1"])
    expect(result.exec_calls).to_have_length(1).fatal()
    expect(result.exec_calls[0][2]["AWS_REGION"]).to_equal("eu-west-1")


@test(name="missing --profile exits non-zero and names --profile")
def missing_profile() -> None:
    result = run_main([])
    expect(result.code).to_equal(2)
    expect(result.stderr).to_contain("--profile")
    expect(result.stderr).to_contain("required")
    expect(result.run_calls).to_have_length(0)
    expect(result.exec_calls).to_have_length(0)


@test(name="empty --profile exits non-zero and says it must not be empty")
def empty_profile() -> None:
    result = run_main(["--profile="])
    expect(result.code).to_equal(2)
    expect(result.stderr).to_contain("must not be empty")
    expect(result.run_calls).to_have_length(0)
    expect(result.exec_calls).to_have_length(0)


@test(name="--help prints usage for --profile and --region and exits 0")
def help_output() -> None:
    result = run_main(["--help"])
    expect(result.code).to_equal(0)
    expect(result.stdout).to_contain("--profile")
    expect(result.stdout).to_contain("--region")
    expect(result.run_calls).to_have_length(0)
    expect(result.exec_calls).to_have_length(0)


@test(name="sign-in runs without stream arguments and without a shell")
def sign_in_inherits_streams() -> None:
    result = run_main(["--profile", "my profile; rm -rf /"])
    expect(result.run_calls).to_have_length(1).fatal()
    args, kwargs = result.run_calls[0]
    expect(args[0]).to_equal([AWS, "sso", "login", "--profile", "my profile; rm -rf /"])
    for name in ("stdin", "stdout", "stderr", "capture_output", "input", "shell"):
        expect(name in kwargs).to_be(False)


@test(name="proxy runs after sign-in with the exact command and endpoint")
def proxy_command() -> None:
    result = run_main(["--profile", "dev"])
    expect(result.order).to_equal(["run", "exec"])
    expect(result.exec_calls).to_have_length(1).fatal()
    file, argv, _env = result.exec_calls[0]
    expect(file).to_equal(UVX)
    expect(argv).to_equal([UVX, PROXY_PACKAGE, MCP_ENDPOINT])
    expect(argv).to_equal([UVX, "mcp-proxy-for-aws@latest", "https://aws-mcp.us-east-1.api.aws/mcp"])
    expect(result.stdout).to_equal("")


@test(name="sign-in failure returns its code, skips the proxy, and prints a hint")
def sign_in_failure_hint() -> None:
    result = run_main(["--profile", "dev"], returncode=3)
    expect(result.code).to_equal(3)
    expect(result.exec_calls).to_have_length(0)
    expect(result.stdout).to_equal("")
    expect(result.stderr).to_contain("dev")
    expect(result.stderr).to_contain("3")
    expect(result.stderr).to_contain("~/.aws/config")
    expect(result.stderr).to_contain("sso_session")


@test(name="KeyboardInterrupt during sign-in returns 130 and skips the proxy")
def sign_in_interrupted() -> None:
    result = run_main(["--profile", "dev"], run_effect=KeyboardInterrupt())
    expect(result.code).to_equal(130)
    expect(result.exec_calls).to_have_length(0)
    expect(result.stdout).to_equal("")
    expect(result.stderr).to_contain("interrupted")


@test(name="OSError from exec returns 126 and reports the OS error")
def exec_oserror() -> None:
    result = run_main(["--profile", "dev"], exec_effect=OSError("boom: no such file"))
    expect(result.code).to_equal(126)
    expect(result.stdout).to_equal("")
    expect(result.stderr).to_contain("boom: no such file")
