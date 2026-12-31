"""
Property 6: everything outside the skip decision is unchanged (login-runs path).
"""

from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from aws_agent_toolkit_auth.cli import DEFAULT_REGION, MCP_ENDPOINT, PROXY_PACKAGE
from tests._helpers import DEFAULT_PATHS, RunResult, legacy_sso_config, run_main, sso_cache_file, sso_session_config

# ------------------------------------------------------------------------------
# CONSTANTS

NOW = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

# ------------------------------------------------------------------------------
# STRATEGIES

_NAME_CHARS = st.characters(whitelist_categories=("Ll", "Lu", "Nd"), max_codepoint=127)
NAMES = st.text(alphabet=_NAME_CHARS, min_size=1, max_size=20)
START_URLS = NAMES.map(lambda host: f"https://{host}.awsapps.com/start")
REGIONS = st.one_of(st.none(), NAMES)
# Seconds before `NOW`; zero means the cache expires exactly now, which is expired.
EXPIRED_SECONDS = st.integers(min_value=0, max_value=10 * 365 * 24 * 3600)

# ------------------------------------------------------------------------------
# PRIVATE FUNCTIONS


def _argv(profile: str, region: str | None) -> list[str]:
    """
    Build the command-line arguments for one run.
    """
    argv: list[str] = [f"--profile={profile}"]

    if region is not None:
        argv.append(f"--region={region}")

    return argv


def _check_login_path(result: RunResult, profile: str, region: str | None) -> None:
    """
    Assert the observable behavior of the unchanged login-then-proxy path.
    """
    aws: str = DEFAULT_PATHS["aws"]
    uvx: str = DEFAULT_PATHS["uvx"]

    expect(result.code).to_be_none()
    expect(result.stdout).to_equal("")
    expect(result.run_calls).to_equal([(([aws, "sso", "login", "--profile", profile],), {"check": False})])
    expect(result.order).to_equal(["run", "exec"])
    expect(len(result.exec_calls)).to_equal(1)

    exec_uvx, exec_cmd, exec_env = result.exec_calls[0]

    expect(exec_uvx).to_equal(uvx)
    expect(exec_cmd).to_equal([uvx, PROXY_PACKAGE, MCP_ENDPOINT])
    expect(exec_env["AWS_PROFILE"]).to_equal(profile)
    expect(exec_env["AWS_REGION"]).to_equal(DEFAULT_REGION if region is None else region)


# ------------------------------------------------------------------------------
# TESTS


@test(name="Property 6: no config and no cache runs login then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, region=REGIONS)
def no_cache_preserves_behavior(profile: str, region: str | None) -> None:
    """
    **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
    """
    result = run_main(_argv(profile, region), now=NOW)

    _check_login_path(result, profile, region)


@test(name="Property 6: a configured profile with no cache file runs login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, start_url=START_URLS, region=REGIONS, use_session=st.booleans())
def configured_without_cache_preserves_behavior(
    profile: str, session: str, start_url: str, region: str | None, use_session: bool
) -> None:
    """
    **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
    """
    config = sso_session_config(profile, session) if use_session else legacy_sso_config(profile, start_url)
    result = run_main(_argv(profile, region), config_text=config, now=NOW)

    _check_login_path(result, profile, region)


@test(name="Property 6: an expired sso_session cache runs login then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, region=REGIONS, seconds=EXPIRED_SECONDS)
def expired_session_cache_preserves_behavior(profile: str, session: str, region: str | None, seconds: int) -> None:
    """
    **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
    """
    result = run_main(
        _argv(profile, region),
        config_text=sso_session_config(profile, session),
        cache_files=sso_cache_file(session, NOW - timedelta(seconds=seconds)),
        now=NOW,
    )

    _check_login_path(result, profile, region)


@test(name="Property 6: an expired legacy start URL cache runs login then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, start_url=START_URLS, region=REGIONS, seconds=EXPIRED_SECONDS)
def expired_legacy_cache_preserves_behavior(profile: str, start_url: str, region: str | None, seconds: int) -> None:
    """
    **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
    """
    result = run_main(
        _argv(profile, region),
        config_text=legacy_sso_config(profile, start_url),
        cache_files=sso_cache_file(start_url, NOW - timedelta(seconds=seconds)),
        now=NOW,
    )

    _check_login_path(result, profile, region)
