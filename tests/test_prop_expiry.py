"""
Property 5: timestamp round trip for the Z and UTC suffix forms.
"""

from datetime import datetime, timezone

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from aws_agent_toolkit_auth.cli import _parse_expiry

# ------------------------------------------------------------------------------
# STRATEGIES

# Timezone-aware UTC datetimes at second precision. Years start at 1000 so
# that %Y always yields four digits.
UTC_SECONDS = st.datetimes(
    min_value=datetime(1000, 1, 1),
    max_value=datetime(9999, 12, 31, 23, 59, 59),
    timezones=st.just(timezone.utc),
).map(lambda value: value.replace(microsecond=0))

# ------------------------------------------------------------------------------
# TESTS


@test(name="Property 5: Z suffix timestamps round-trip")
@settings(max_examples=100, deadline=None)
@given(moment=UTC_SECONDS)
def z_suffix_round_trips(moment: datetime) -> None:
    """
    **Validates: Requirements 2.1, 2.3**
    """
    text = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    expect(_parse_expiry(text)).to_equal(moment)


@test(name="Property 5: UTC suffix timestamps round-trip")
@settings(max_examples=100, deadline=None)
@given(moment=UTC_SECONDS)
def utc_suffix_round_trips(moment: datetime) -> None:
    """
    **Validates: Requirements 2.1, 2.3**
    """
    text = moment.strftime("%Y-%m-%dT%H:%M:%SUTC")
    expect(_parse_expiry(text)).to_equal(moment)
