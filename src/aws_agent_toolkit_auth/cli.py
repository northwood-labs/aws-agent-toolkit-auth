"""
Launcher that signs in with AWS SSO, then starts the AWS MCP proxy.
"""

import argparse
import configparser
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

# ------------------------------------------------------------------------------
# CONSTANTS

MCP_ENDPOINT = "https://aws-mcp.us-east-1.api.aws/mcp"
PROXY_PACKAGE = "mcp-proxy-for-aws@latest"
DEFAULT_REGION = "us-west-2"
BREW_FORMULAE: dict[str, str] = {"aws": "awscli", "uvx": "uv"}

# ------------------------------------------------------------------------------
# PRIVATE FUNCTIONS


def _non_empty(value: str) -> str:
    """
    Argparse type function that rejects empty strings.
    """
    if value == "":
        raise argparse.ArgumentTypeError("value must not be empty")

    return value


def _build_parser() -> argparse.ArgumentParser:
    """
    Build the argument parser for the launcher.
    """
    parser = argparse.ArgumentParser(
        prog="aws-agent-toolkit-auth",
        description=f"Run 'aws sso login' for a profile, then start {PROXY_PACKAGE} against {MCP_ENDPOINT}.",
    )
    parser.add_argument(
        "--profile",
        required=True,
        type=_non_empty,
        help="AWS CLI profile to sign in with. Also exported to the proxy as AWS_PROFILE.",
    )
    parser.add_argument(
        "--region",
        default=DEFAULT_REGION,
        help="AWS region exported to the proxy as AWS_REGION (default: %(default)s).",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {version('aws-agent-toolkit-auth')}",
    )

    return parser


def _login_command(aws: str, profile: str) -> list[str]:
    """
    Build the argument list for AWS SSO sign-in.
    """
    return [aws, "sso", "login", "--profile", profile]


def _proxy_command(uvx: str) -> list[str]:
    """
    Build the argument list for the MCP proxy.
    """
    return [uvx, PROXY_PACKAGE, MCP_ENDPOINT]


def _proxy_env(
    base: Mapping[str, str],
    profile: str,
    region: str,
) -> dict[str, str]:
    """
    Copy the base environment and set AWS_PROFILE and AWS_REGION.
    """
    env: dict[str, str] = dict(base)
    env["AWS_PROFILE"] = profile
    env["AWS_REGION"] = region

    return env


def _find_missing() -> list[str]:
    """
    Return the required executables that are not on PATH, in check order.
    """
    return [name for name in ("aws", "uvx") if shutil.which(name) is None]


def _missing_message(missing: list[str]) -> str:
    """
    Build one message naming every missing executable and how to install it.
    """
    formulae: str = " ".join(BREW_FORMULAE[name] for name in missing)
    names: str = ", ".join(missing)

    if len(missing) == 1:
        return f"required command not found on PATH: {names}. Install it with Homebrew: brew install {formulae}"

    return f"required commands not found on PATH: {names}. Install them with Homebrew: brew install {formulae}"


def _error(message: str) -> None:
    """
    Write an error message to standard error.
    """
    print(f"aws-agent-toolkit-auth: {message}", file=sys.stderr)


def _exit_code(returncode: int) -> int:
    """
    Map a child return code to a launcher exit code.

    A negative code means the child was killed by signal N, which becomes
    128 + N.
    """
    if returncode < 0:
        return 128 - returncode

    return returncode


def _config_path(env: Mapping[str, str]) -> Path:
    """
    Return $AWS_CONFIG_FILE if set and non-empty, else ~/.aws/config.
    """
    override: str = env.get("AWS_CONFIG_FILE", "")

    if override:
        return Path(override)

    return Path.home() / ".aws" / "config"


def _sso_cache_dir() -> Path:
    """
    Return ~/.aws/sso/cache, resolved at call time so HOME changes apply.
    """
    return Path.home() / ".aws" / "sso" / "cache"


def _cache_key(config_path: Path, profile: str) -> str | None:
    """
    Resolve the profile to sha1(sso_session) or sha1(sso_start_url).

    An sso_session value takes precedence over sso_start_url. Return None when
    the file, the section, or both keys are absent, or the file cannot be
    read or parsed.
    """
    parser: configparser.ConfigParser = configparser.ConfigParser(interpolation=None, strict=False)

    try:
        with config_path.open(encoding="utf-8") as handle:
            parser.read_file(handle)
    except (OSError, ValueError, configparser.Error):
        return None

    section: str = "default" if profile == "default" else f"profile {profile}"

    if not parser.has_section(section):
        return None

    for option in ("sso_session", "sso_start_url"):
        value: str = parser.get(section, option, fallback="").strip()

        if value:
            return hashlib.sha1(value.encode("utf-8"), usedforsecurity=False).hexdigest()

    return None


def _parse_expiry(value: object) -> datetime | None:
    """
    Parse an expiresAt value into an aware UTC datetime.

    Accept an ISO 8601 string with a Z suffix, a UTC offset, or the older UTC
    suffix. A naive result is treated as UTC. Return None for anything else.
    """
    if not isinstance(value, str):
        return None

    text: str = value.strip()

    if text.endswith("UTC"):
        text = text[: -len("UTC")] + "+00:00"
    elif text.endswith("Z"):
        text = text[:-1] + "+00:00"

    try:
        parsed: datetime = datetime.fromisoformat(text)
    except ValueError:
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def _cache_is_valid(config_path: Path, cache_dir: Path, profile: str, now: datetime) -> bool:
    """
    Return True only when the profile's SSO cache file holds a JSON object whose
    expiresAt is later than now. Never raises.
    """
    try:
        key: str | None = _cache_key(config_path, profile)

        if key is None:
            return False

        data: object = json.loads((cache_dir / f"{key}.json").read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            return False

        expiry: datetime | None = _parse_expiry(data.get("expiresAt"))

        if expiry is None:
            return False

        return expiry > now
    except (OSError, ValueError, KeyError, TypeError, RecursionError, configparser.Error):
        return False


# ------------------------------------------------------------------------------
# PUBLIC FUNCTIONS


def main(argv: Sequence[str] | None = None) -> int:
    """
    Sign in with AWS SSO, then replace this process with the MCP proxy.
    """
    args: argparse.Namespace = _build_parser().parse_args(argv)
    profile: str = args.profile
    region: str = args.region

    missing: list[str] = _find_missing()

    if missing:
        _error(_missing_message(missing))

        return 127

    aws: str | None = shutil.which("aws")
    uvx: str | None = shutil.which("uvx")

    if aws is None or uvx is None:
        # PATH changed between the check and the lookup.
        _error(_missing_message(_find_missing() or ["aws", "uvx"]))

        return 127

    if not _cache_is_valid(_config_path(os.environ), _sso_cache_dir(), profile, datetime.now(timezone.utc)):
        try:
            result: subprocess.CompletedProcess[bytes] = subprocess.run(_login_command(aws, profile), check=False)
        except KeyboardInterrupt:
            _error(f"sign-in for profile '{profile}' was interrupted.")

            return 130

        if result.returncode != 0:
            _error(
                f"'aws sso login --profile {profile}' failed with exit code "
                f"{result.returncode}. Check that profile '{profile}' exists in "
                "~/.aws/config and has SSO settings (sso_session or "
                "sso_start_url)."
            )

            return _exit_code(result.returncode)

    env: dict[str, str] = _proxy_env(os.environ, profile, region)

    try:
        os.execvpe(uvx, _proxy_command(uvx), env)
    except OSError as err:
        _error(f"could not start the MCP proxy: {err}")

        return 126
