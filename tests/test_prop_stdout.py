"""
Property test that nothing reaches standard output before the proxy starts.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import run_main

# NUL cannot appear in an argv entry.
_NO_NUL = st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",))
_PROFILES = st.text(alphabet=_NO_NUL, min_size=1)
_REGIONS = st.text(alphabet=_NO_NUL)


@test(name="Property 6: stdout is empty when the proxy is started")
@settings(max_examples=100, deadline=None)
@given(profile=_PROFILES, region=_REGIONS)
def stdout_empty_at_exec(profile: str, region: str) -> None:
    """
    **Validates: Requirements 5.2**
    """
    result = run_main([f"--profile={profile}", f"--region={region}"])

    # The exec double writes nothing, so empty captured stdout after the run
    # means nothing was written up to and including the exec call.
    expect(result.order).to_equal(["run", "exec"])
    expect(result.stdout).to_equal("")
