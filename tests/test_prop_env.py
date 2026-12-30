"""
Property test for the environment passed to the proxy.
"""

import os
from unittest import mock

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import run_main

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

    expected = {**parent, "AWS_PROFILE": profile, "AWS_REGION": region}
    expect(len(result.exec_calls)).to_equal(1)
    expect(dict(result.exec_calls[0][2])).to_equal(expected)
