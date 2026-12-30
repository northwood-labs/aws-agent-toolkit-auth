"""
Property 3: a failed sign-in stops the launcher and preserves the exit code.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import run_main

# ------------------------------------------------------------------------------
# STRATEGIES

# Non-empty profile names without NUL or surrogates (neither can be in argv).
PROFILES = st.text(
    alphabet=st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",)),
    min_size=1,
)
EXIT_CODES = st.integers(min_value=1, max_value=255)

# ------------------------------------------------------------------------------
# TESTS


@test(name="failed sign-in returns its exit code and never starts the proxy")
@settings(max_examples=100, deadline=None)
@given(profile=PROFILES, code=EXIT_CODES)
def failed_login_stops_launcher(profile: str, code: int) -> None:
    """
    **Validates: Requirements 3.1, 3.2**
    """
    result = run_main([f"--profile={profile}"], returncode=code)

    expect(result.code).to_equal(code)
    expect(result.exec_calls).to_equal([])
