"""
Property 1: a valid SSO cache skips login.
Property 2: an absent or expired SSO cache runs login once, then the proxy.
"""

from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import (
    DEFAULT_PATHS,
    RunResult,
    legacy_sso_config,
    run_main,
    sso_cache_file,
    sso_session_config,
)

# ------------------------------------------------------------------------------
# CONSTANTS

NOW = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

# ------------------------------------------------------------------------------
# STRATEGIES

_NAME_CHARS = st.characters(whitelist_categories=("Ll", "Lu", "Nd"), max_codepoint=127)
NAMES = st.text(alphabet=_NAME_CHARS, min_size=1, max_size=20)
START_URLS = NAMES.map(lambda host: f"https://{host}.awsapps.com/start")
# Seconds past `NOW`; always strictly in the future.
FUTURE_SECONDS = st.integers(min_value=1, max_value=10 * 365 * 24 * 3600)
# Seconds before `NOW`; zero is the boundary where expiresAt equals now.
EXPIRED_SECONDS = st.integers(min_value=0, max_value=10 * 365 * 24 * 3600)

# ------------------------------------------------------------------------------
# PRIVATE FUNCTIONS


def _expect_login_then_proxy(result: RunResult, profile: str) -> None:
    """
    Assert login ran exactly once with the login command, then the proxy ran.
    """
    expected_login = [DEFAULT_PATHS["aws"], "sso", "login", "--profile", profile]

    expect(len(result.run_calls)).to_equal(1)
    expect(list(result.run_calls[0][0][0])).to_equal(expected_login)
    expect(len(result.exec_calls)).to_equal(1)
    expect(result.order).to_equal(["run", "exec"])


# ------------------------------------------------------------------------------
# TESTS


@test(name="Property 1: a valid sso_session cache skips login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, seconds=FUTURE_SECONDS)
def valid_session_cache_skips_login(profile: str, session: str, seconds: int) -> None:
    """
    **Validates: Requirements 1.1, 2.1**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=sso_session_config(profile, session),
        cache_files=sso_cache_file(session, NOW + timedelta(seconds=seconds)),
        now=NOW,
    )

    expect(result.run_calls).to_equal([])
    expect(len(result.exec_calls)).to_equal(1)


@test(name="Property 1: a valid legacy start URL cache skips login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, start_url=START_URLS, seconds=FUTURE_SECONDS)
def valid_legacy_cache_skips_login(profile: str, start_url: str, seconds: int) -> None:
    """
    **Validates: Requirements 1.2, 2.1**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=legacy_sso_config(profile, start_url),
        cache_files=sso_cache_file(start_url, NOW + timedelta(seconds=seconds)),
        now=NOW,
    )

    expect(result.run_calls).to_equal([])
    expect(len(result.exec_calls)).to_equal(1)


@test(name="Property 2: an absent cache runs login once, then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, start_url=START_URLS, use_session=st.booleans())
def absent_cache_runs_login(profile: str, session: str, start_url: str, use_session: bool) -> None:
    """
    **Validates: Requirements 2.2**
    """
    config = sso_session_config(profile, session) if use_session else legacy_sso_config(profile, start_url)
    result = run_main([f"--profile={profile}"], config_text=config, now=NOW)

    _expect_login_then_proxy(result, profile)


@test(name="Property 2: an expired sso_session cache runs login once, then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, seconds=EXPIRED_SECONDS)
def expired_session_cache_runs_login(profile: str, session: str, seconds: int) -> None:
    """
    **Validates: Requirements 2.3**

    A `seconds` value of zero covers the boundary where expiresAt equals now.
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=sso_session_config(profile, session),
        cache_files=sso_cache_file(session, NOW - timedelta(seconds=seconds)),
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 2: an expired legacy start URL cache runs login once, then the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, start_url=START_URLS, seconds=EXPIRED_SECONDS)
def expired_legacy_cache_runs_login(profile: str, start_url: str, seconds: int) -> None:
    """
    **Validates: Requirements 2.3**

    A `seconds` value of zero covers the boundary where expiresAt equals now.
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=legacy_sso_config(profile, start_url),
        cache_files=sso_cache_file(start_url, NOW - timedelta(seconds=seconds)),
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 2: expiresAt equal to now runs login")
def expiry_equal_to_now_runs_login() -> None:
    """
    **Validates: Requirements 2.3**
    """
    result = run_main(
        ["--profile=dev"],
        config_text=sso_session_config("dev", "work"),
        cache_files=sso_cache_file("work", NOW),
        now=NOW,
    )

    _expect_login_then_proxy(result, "dev")
