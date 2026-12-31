"""
Property 4: the cache file name is the SHA-1 hex digest, and sso_session wins.
"""

import hashlib
from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import (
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
FUTURE = st.integers(min_value=1, max_value=10 * 365 * 24 * 3600).map(lambda s: NOW + timedelta(seconds=s))

# ------------------------------------------------------------------------------
# PRIVATE FUNCTIONS


def _reference_name(value: str) -> str:
    """
    Reference cache file name: SHA-1 hex digest of the value plus .json.
    """
    return hashlib.sha1(value.encode("utf-8"), usedforsecurity=False).hexdigest() + ".json"


def _cache_at_reference(value: str, expires_at: datetime) -> dict[str, str]:
    """
    Build a cache_files entry named by the reference digest, not the helper.
    """
    (content,) = sso_cache_file(value, expires_at).values()

    return {_reference_name(value): content}


# ------------------------------------------------------------------------------
# TESTS


@test(name="Property 4: sso_session cache is found at the SHA-1 reference name")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, expires_at=FUTURE)
def session_cache_name_matches_reference(profile: str, session: str, expires_at: datetime) -> None:
    """
    **Validates: Requirements 2.7**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=sso_session_config(profile, session),
        cache_files=_cache_at_reference(session, expires_at),
        now=NOW,
    )

    expect(result.run_calls).to_equal([])
    expect(len(result.exec_calls)).to_equal(1)


@test(name="Property 4: legacy cache is found at the SHA-1 reference name")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, start_url=START_URLS, expires_at=FUTURE)
def legacy_cache_name_matches_reference(profile: str, start_url: str, expires_at: datetime) -> None:
    """
    **Validates: Requirements 2.7**
    """
    result = run_main(
        [f"--profile={profile}"],
        config_text=legacy_sso_config(profile, start_url),
        cache_files=_cache_at_reference(start_url, expires_at),
        now=NOW,
    )

    expect(result.run_calls).to_equal([])
    expect(len(result.exec_calls)).to_equal(1)


@test(name="Property 4: sso_session wins over sso_start_url")
@settings(max_examples=100, deadline=None)
@given(profile=NAMES, session=NAMES, start_url=START_URLS, expires_at=FUTURE)
def session_wins_over_start_url(profile: str, session: str, start_url: str, expires_at: datetime) -> None:
    """
    **Validates: Requirements 2.6**
    A valid cache at the sso_session hash skips login. A valid cache only at the
    sso_start_url hash does not.
    """
    config = sso_session_config(profile, session, start_url=start_url)

    session_result = run_main(
        [f"--profile={profile}"],
        config_text=config,
        cache_files=_cache_at_reference(session, expires_at),
        now=NOW,
    )

    expect(session_result.run_calls).to_equal([])
    expect(len(session_result.exec_calls)).to_equal(1)

    url_result = run_main(
        [f"--profile={profile}"],
        config_text=config,
        cache_files=_cache_at_reference(start_url, expires_at),
        now=NOW,
    )

    expect(len(url_result.run_calls)).to_equal(1)
    expect(url_result.order).to_equal(["run", "exec"])
