"""
Property test for missing dependencies.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from tryke import expect, test

from tests._helpers import DEFAULT_PATHS, run_main

_FORMULAE = {"aws": "awscli", "uvx": "uv"}


@test(name="Property 7: missing dependencies stop everything and are all reported")
@settings(max_examples=100, deadline=None)
@given(missing=st.sets(st.sampled_from(["aws", "uvx"]), min_size=1))
def missing_dependencies_are_reported(missing: set[str]) -> None:
    """
    **Validates: Requirements 3.5, 3.8, 3.9, 3.10, 3.11, 4.7**
    """
    paths: dict[str, str | None] = {name: (None if name in missing else path) for name, path in DEFAULT_PATHS.items()}
    result = run_main(["--profile=dev"], paths=paths)

    expect(result.code).to_equal(127)
    expect(result.run_calls).to_equal([])
    expect(result.exec_calls).to_equal([])
    expect(result.stdout).to_equal("")
    expect("brew install" in result.stderr).to_be_truthy()
    install = result.stderr.split("brew install", 1)[1]
    for name in missing:
        expect(name in result.stderr).to_be_truthy()
        expect(_FORMULAE[name] in install.split()).to_be_truthy()
