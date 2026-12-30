"""
Property test for argument parsing.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from aws_agent_toolkit_auth.cli import _build_parser

# NUL cannot appear in a real argv entry.
_NO_NUL = st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",))
_PROFILES = st.text(alphabet=_NO_NUL, min_size=1)
_REGIONS = st.text(alphabet=_NO_NUL)


@test(name="Property 1: arguments round-trip through the parser")
@settings(max_examples=100, deadline=None)
@given(profile=_PROFILES, region=_REGIONS)
def arguments_round_trip(profile: str, region: str) -> None:
    """
    **Validates: Requirements 1.1, 1.2**
    """
    args = _build_parser().parse_args([f"--profile={profile}", f"--region={region}"])

    expect(args.profile).to_equal(profile)
    expect(args.region).to_equal(region)
