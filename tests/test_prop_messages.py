"""
Property test for sign-in failure messages.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import run_main

# NUL cannot appear in a real argv entry.
_NO_NUL = st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",))
_PROFILES = st.text(alphabet=_NO_NUL, min_size=1)
_EXIT_CODES = st.integers(min_value=1, max_value=255)


@test(name="Property 4: failure messages name the profile and code, and use only stderr")
@settings(max_examples=100, deadline=None)
@given(profile=_PROFILES, code=_EXIT_CODES)
def failure_message_uses_stderr(profile: str, code: int) -> None:
    """
    **Validates: Requirements 3.3, 3.7, 5.1**
    """
    result = run_main([f"--profile={profile}"], returncode=code)

    expect(result.stderr).to_contain(profile)
    expect(result.stderr).to_contain(str(code))
    expect(result.stdout).to_equal("")
