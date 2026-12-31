"""
Property test for the environment passed to the proxy.
"""

import os
from datetime import datetime, timedelta, timezone
from unittest import mock

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import run_main, sso_cache_file, sso_session_config

# NUL cannot appear in an argv entry or an environment string.
_NO_NUL = st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",))
_KEYS = st.text(alphabet=st.characters(blacklist_characters="\x00=", blacklist_categories=("Cs",)), min_size=1)
_ENVS = st.dictionaries(_KEYS, st.text(alphabet=_NO_NUL))
_PROFILES = st.text(alphabet=_NO_NUL, min_size=1)
_REGIONS = st.text(alphabet=_NO_NUL)


@test(name="Property 5: proxy env is the parent env with exactly two overrides")
@settings(max_examples=100, deadline=None)
@given(parent=_ENVS, profile=_PROFILES, region=_REGIONS)
def proxy_env_has_two_overrides(parent: dict[str, str], profile: str, region: str) -> None:
    """
    **Validates: Requirements 4.2, 4.3, 4.4**
    """
    with mock.patch.dict(os.environ, parent, clear=True):
        result = run_main([f"--profile={profile}", f"--region={region}"])

    expect(len(result.exec_calls)).to_equal(1)
    received = dict(result.exec_calls[0][2])
    # run_main points HOME and AWS_CONFIG_FILE at a temporary home.
    isolation = {k: received[k] for k in ("HOME", "AWS_CONFIG_FILE")}
    expected = {**parent, **isolation, "AWS_PROFILE": profile, "AWS_REGION": region}
    expect(received).to_equal(expected)


_NOW = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
_NAMES = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-", min_size=1, max_size=20)


@test(name="Property 6: skip path passes the same proxy command and env as the login path")
@settings(max_examples=100, deadline=None)
@given(parent=_ENVS, profile=_NAMES, session=_NAMES, region=_REGIONS)
def proxy_env_matches_on_skip_path(parent: dict[str, str], profile: str, session: str, region: str) -> None:
    """
    **Validates: Requirements 3.5**
    """
    argv = [f"--profile={profile}", f"--region={region}"]
    config = sso_session_config(profile, session)
    with mock.patch.dict(os.environ, parent, clear=True):
        login = run_main(argv, config_text=config, now=_NOW)
        skip = run_main(
            argv,
            config_text=config,
            cache_files=sso_cache_file(session, _NOW + timedelta(hours=1)),
            now=_NOW,
        )
    expect(len(login.run_calls)).to_equal(1)
    expect(skip.run_calls).to_equal([])
    expect(len(skip.exec_calls)).to_equal(1)
    expect(skip.exec_calls[0][0]).to_equal(login.exec_calls[0][0])
    expect(skip.exec_calls[0][1]).to_equal(login.exec_calls[0][1])
    received = dict(skip.exec_calls[0][2])
    isolation = {k: received[k] for k in ("HOME", "AWS_CONFIG_FILE")}
    expected = {**parent, **isolation, "AWS_PROFILE": profile, "AWS_REGION": region}
    expect(received).to_equal(expected)
