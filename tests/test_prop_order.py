"""
Property 2: sign-in runs first, with the profile as one argument, and the proxy
runs only after it.

**Validates: Requirements 2.1, 2.2, 2.4, 4.1**
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import DEFAULT_PATHS, run_main

AWS = DEFAULT_PATHS["aws"]
UVX = DEFAULT_PATHS["uvx"]

# NUL cannot appear in an argument vector.
_NO_NUL = st.characters(blacklist_characters="\x00")
_PROFILES = st.text(_NO_NUL, min_size=1)
_REGIONS = st.text(_NO_NUL)


@test(name="property 2: sign-in runs once, then exec runs once")
@given(profile=_PROFILES, region=_REGIONS)
@settings(max_examples=100)
def sign_in_then_exec(profile: str, region: str) -> None:
    result = run_main([f"--profile={profile}", f"--region={region}"])

    expect(result.order).to_equal(["run", "exec"])
    expect(result.run_calls).to_have_length(1).fatal()
    expect(result.exec_calls).to_have_length(1).fatal()

    args, kwargs = result.run_calls[0]
    expect(list(args)).to_equal([[AWS, "sso", "login", "--profile", profile]])
    expect(kwargs.get("shell", False)).to_equal(False)

    for stream in ("stdin", "stdout", "stderr"):
        expect(stream in kwargs).to_equal(False)
