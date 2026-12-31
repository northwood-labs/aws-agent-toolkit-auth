"""
Example tests for the launcher. No real `aws` or `uvx` runs.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest import mock

from tryke import expect, test

from aws_agent_toolkit_auth.cli import DEFAULT_REGION, MCP_ENDPOINT, PROXY_PACKAGE
from tests._helpers import DEFAULT_PATHS, run_main, sso_cache_file, sso_session_config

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


NOW = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
FUTURE = NOW + timedelta(hours=1)


@test(name="expiresAt exactly equal to now runs login")
def expiry_equal_to_now_runs_login() -> None:
    result = run_main(
        ["--profile", "dev"],
        config_text=sso_session_config("dev", "work"),
        cache_files=sso_cache_file("work", NOW),
        now=NOW,
    )
    expect(result.order).to_equal(["run", "exec"])


@test(name="default profile resolves from the [default] section")
def default_profile_uses_default_section() -> None:
    result = run_main(
        ["--profile", "default"],
        config_text=sso_session_config("default", "work"),
        cache_files=sso_cache_file("work", FUTURE),
        now=NOW,
    )
    expect(result.run_calls).to_have_length(0)
    expect(result.exec_calls).to_have_length(1)


@test(name="valid cache for a different session does not skip login")
def other_session_cache_does_not_skip_login() -> None:
    result = run_main(
        ["--profile", "dev"],
        config_text=sso_session_config("dev", "work"),
        cache_files=sso_cache_file("other", FUTURE),
        now=NOW,
    )
    expect(result.order).to_equal(["run", "exec"])


@test(name="missing executable returns 127 without reading config or cache")
def missing_executable_reads_no_files() -> None:
    reads: list[str] = []
    original_open = Path.open

    def spy_open(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        # Package metadata reads (--version support) are not config or cache.
        if "r" in mode and ".aws" in self.parts:
            reads.append(str(self))

        return original_open(self, mode, *args, **kwargs)

    with mock.patch.object(Path, "open", spy_open):
        result = run_main(
            ["--profile", "dev"],
            paths={"aws": None, "uvx": UVX},
            config_text=sso_session_config("dev", "work"),
            cache_files=sso_cache_file("work", FUTURE),
            now=NOW,
        )

    expect(result.code).to_equal(127)
    expect(reads).to_equal([])
    expect(result.run_calls).to_have_length(0)
    expect(result.exec_calls).to_have_length(0)
