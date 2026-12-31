"""
Property 3: an unusable cache runs login without raising.
"""

import json
from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import (
    DEFAULT_PATHS,
    RunResult,
    cache_file_name,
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

_JSON_VALUES = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | st.text(max_size=10),
    lambda children: st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=5), children, max_size=3),
    max_leaves=6,
)

# Letters only, so no ISO 8601 parser can read the value as a timestamp.
_UNPARSEABLE_TIMESTAMPS = st.text(alphabet=st.characters(whitelist_categories=("Ll", "Lu")), max_size=20)

_NON_STRING_EXPIRY = (
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | st.lists(st.integers(), max_size=3)
)

CORRUPT_CONTENTS = st.one_of(
    # Arbitrary text, which is almost never a JSON object with a valid expiresAt.
    st.text(max_size=50),
    # JSON arrays.
    st.lists(_JSON_VALUES, max_size=4).map(json.dumps),
    # Objects without expiresAt.
    st.dictionaries(st.text(max_size=8).filter(lambda key: key != "expiresAt"), _JSON_VALUES, max_size=4).map(
        json.dumps
    ),
    # Non-string expiresAt.
    _NON_STRING_EXPIRY.map(lambda value: json.dumps({"expiresAt": value})),
    # Unparseable string expiresAt.
    _UNPARSEABLE_TIMESTAMPS.map(lambda value: json.dumps({"expiresAt": value})),
)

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


@test(name="Property 3: corrupt sso_session cache contents run login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, content=CORRUPT_CONTENTS)
def corrupt_session_cache_runs_login(profile: str, session: str, content: str) -> None:
    """
    **Validates: Requirements 2.4**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=sso_session_config(profile, session),
        cache_files={cache_file_name(session): content},
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 3: corrupt legacy start URL cache contents run login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, start_url=START_URLS, content=CORRUPT_CONTENTS)
def corrupt_legacy_cache_runs_login(profile: str, start_url: str, content: str) -> None:
    """
    **Validates: Requirements 2.4**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=legacy_sso_config(profile, start_url),
        cache_files={cache_file_name(start_url): content},
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 3: a missing config file runs login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, seconds=st.integers(min_value=1, max_value=10 * 365 * 24 * 3600))
def missing_config_file_runs_login(profile: str, session: str, seconds: int) -> None:
    """
    **Validates: Requirements 2.5**
    A valid cache exists, but without a config file nothing maps the profile to it.
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=None,
        cache_files=sso_cache_file(session, NOW + timedelta(seconds=seconds)),
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 3: a missing profile section runs login")
@settings(max_examples=100, deadline=None)
@given(
    profile=NAMES,
    other=NAMES,
    session=NAMES,
    seconds=st.integers(min_value=1, max_value=10 * 365 * 24 * 3600),
)
def missing_profile_section_runs_login(profile: str, other: str, session: str, seconds: int) -> None:
    """
    **Validates: Requirements 2.5**
    The config defines a different profile, and a valid cache exists for it.
    """
    if other == profile:
        other = other + "x"

    result = run_main(
        [f"--profile={profile}"],
        config_text=sso_session_config(other, session),
        cache_files=sso_cache_file(session, NOW + timedelta(seconds=seconds)),
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)


@test(name="Property 3: a profile without SSO keys runs login")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, seconds=st.integers(min_value=1, max_value=10 * 365 * 24 * 3600))
def profile_without_sso_keys_runs_login(profile: str, session: str, seconds: int) -> None:
    """
    **Validates: Requirements 2.5**
    """
    section = "default" if profile == "default" else f"profile {profile}"

    result = run_main(
        [f"--profile={profile}"],
        config_text=f"[{section}]\nregion = us-east-1\n",
        cache_files=sso_cache_file(session, NOW + timedelta(seconds=seconds)),
        now=NOW,
    )

    _expect_login_then_proxy(result, profile)
