"""
Shared helpers for running `main` with process execution replaced.
"""

import contextlib
import io
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from unittest import mock

from aws_agent_toolkit_auth.cli import main

DEFAULT_PATHS = {"aws": "/usr/local/bin/aws", "uvx": "/usr/local/bin/uvx"}


@dataclass
class RunResult:
    """
    Everything observed during one call to `main`.
    """

    # Return value of main, or the SystemExit code (argparse), or None.
    code: int | str | None
    stdout: str
    stderr: str
    which_calls: list[str] = field(default_factory=list)
    run_calls: list[tuple[Any, Mapping[str, Any]]] = field(default_factory=list)
    exec_calls: list[tuple[Any, ...]] = field(default_factory=list)
    # Order in which the patched process functions were called.
    order: list[str] = field(default_factory=list)


def run_main(
    argv: Sequence[str],
    *,
    paths: Mapping[str, str | None] | None = None,
    returncode: int = 0,
    run_effect: BaseException | Callable[..., Any] | None = None,
    exec_effect: BaseException | None = None,
) -> RunResult:
    """
    Run `main(argv)` with `shutil.which`, `subprocess.run`, and `os.execvpe` patched.

    `paths` maps executable names to resolved paths (None means not found).
    No real `aws` or `uvx` ever runs.
    """
    resolved = dict(DEFAULT_PATHS if paths is None else paths)
    order: list[str] = []
    which_calls: list[str] = []

    def fake_which(name: str, *args: Any, **kwargs: Any) -> str | None:
        which_calls.append(name)
        return resolved.get(name)

    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        order.append("run")
        if run_effect is not None:
            if isinstance(run_effect, BaseException):
                raise run_effect
            return run_effect(*args, **kwargs)  # type: ignore[no-any-return]
        return subprocess.CompletedProcess(args=args[0] if args else [], returncode=returncode)

    out, err = io.StringIO(), io.StringIO()
    code: int | str | None = None
    with (
        mock.patch("aws_agent_toolkit_auth.cli.shutil.which", side_effect=fake_which),
        mock.patch("aws_agent_toolkit_auth.cli.subprocess.run", side_effect=fake_run) as run_mock,
        mock.patch("aws_agent_toolkit_auth.cli.os.execvpe", side_effect=exec_effect) as exec_mock,
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        exec_mock.side_effect = _recorder(order, "exec", exec_effect)
        try:
            code = main(list(argv))
        except SystemExit as exit_:
            code = exit_.code  # type: ignore[assignment]

    return RunResult(
        code=code,
        stdout=out.getvalue(),
        stderr=err.getvalue(),
        which_calls=which_calls,
        run_calls=[(c.args, c.kwargs) for c in run_mock.call_args_list],
        exec_calls=[c.args for c in exec_mock.call_args_list],
        order=order,
    )


def _recorder(order: list[str], name: str, effect: BaseException | None) -> Callable[..., None]:
    def record(*args: Any, **kwargs: Any) -> None:
        order.append(name)
        if effect is not None:
            raise effect

    return record
