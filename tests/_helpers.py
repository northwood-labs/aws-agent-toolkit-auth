"""
Shared helpers for running `main` with process execution replaced.
"""

import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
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
    config_text: str | None = None,
    cache_files: Mapping[str, str] | None = None,
    now: datetime | None = None,
) -> RunResult:
    """
    Run `main(argv)` with `shutil.which`, `subprocess.run`, and `os.execvpe` patched.

    `paths` maps executable names to resolved paths (None means not found).
    No real `aws` or `uvx` ever runs.

    `config_text` is written to the AWS config file and `cache_files` maps file
    names to contents inside the SSO cache directory. Both live in a temporary
    home directory that `HOME` and `AWS_CONFIG_FILE` point at, so the real
    `~/.aws` is never read. With no arguments the home is empty. When `now` is
    given, `aws_agent_toolkit_auth.cli.datetime.now()` returns it.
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
        tempfile.TemporaryDirectory() as home_dir,
        contextlib.ExitStack() as stack,
    ):
        home = Path(home_dir)
        _write_home(home, config_text, cache_files)
        stack.enter_context(
            mock.patch.dict(
                os.environ,
                {"HOME": str(home), "AWS_CONFIG_FILE": str(home / ".aws" / "config")},
            )
        )

        if now is not None:
            # create=True: the module only imports datetime once the fix lands.
            stack.enter_context(mock.patch("aws_agent_toolkit_auth.cli.datetime", _fixed_datetime(now), create=True))

        code, out_text, err_text, run_calls, exec_calls = _invoke(argv, fake_which, fake_run, exec_effect, order)

    return RunResult(
        code=code,
        stdout=out_text,
        stderr=err_text,
        which_calls=which_calls,
        run_calls=run_calls,
        exec_calls=exec_calls,
        order=order,
    )


def _profile_section(profile: str) -> str:
    return "default" if profile == "default" else f"profile {profile}"


def sso_session_config(profile: str, session: str, start_url: str | None = None) -> str:
    """
    Build AWS config text for a profile that uses an `sso_session`.

    The `[sso-session <session>]` section is included. When `start_url` is
    given, the profile also gets a legacy `sso_start_url` line, which lets
    tests check that `sso_session` takes precedence.
    """
    legacy = f"sso_start_url = {start_url}\n" if start_url is not None else ""

    return (
        f"[{_profile_section(profile)}]\n"
        f"sso_session = {session}\n"
        f"{legacy}"
        "sso_account_id = 123456789012\n"
        "sso_role_name = Admin\n"
        "region = us-east-1\n"
        "\n"
        f"[sso-session {session}]\n"
        "sso_start_url = https://example.awsapps.com/start\n"
        "sso_region = us-east-1\n"
    )


def legacy_sso_config(profile: str, start_url: str) -> str:
    """
    Build AWS config text for a legacy profile with `sso_start_url` only.
    """
    return (
        f"[{_profile_section(profile)}]\n"
        f"sso_start_url = {start_url}\n"
        "sso_region = us-east-1\n"
        "sso_account_id = 123456789012\n"
        "sso_role_name = Admin\n"
        "region = us-east-1\n"
    )


def cache_file_name(key: str) -> str:
    """
    Return the SSO cache file name for a session name or start URL.
    """
    return hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json"  # noqa: S324


def sso_cache_file(key: str, expires_at: datetime) -> dict[str, str]:
    """
    Build a `cache_files` entry for `run_main`.

    The file is named by the SHA-1 hex digest of `key` (a session name or a
    start URL) and holds JSON with `expiresAt` formatted as UTC with a `Z`
    suffix. A naive `expires_at` is treated as UTC.
    """
    aware = (
        expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at.astimezone(timezone.utc)
    )
    content = json.dumps({"expiresAt": aware.strftime("%Y-%m-%dT%H:%M:%SZ")})

    return {cache_file_name(key): content}


def _write_home(home: Path, config_text: str | None, cache_files: Mapping[str, str] | None) -> None:
    aws_dir = home / ".aws"
    aws_dir.mkdir()

    if config_text is not None:
        (aws_dir / "config").write_text(config_text, encoding="utf-8")

    if cache_files:
        cache_dir = aws_dir / "sso" / "cache"
        cache_dir.mkdir(parents=True)

        for name, content in cache_files.items():
            (cache_dir / name).write_text(content, encoding="utf-8")


def _fixed_datetime(fixed: datetime) -> type[datetime]:
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> "FixedDatetime":  # type: ignore[override]
            return fixed.astimezone(tz) if tz is not None else fixed  # type: ignore[return-value]

    return FixedDatetime


def _invoke(
    argv: Sequence[str],
    fake_which: Callable[..., str | None],
    fake_run: Callable[..., subprocess.CompletedProcess[Any]],
    exec_effect: BaseException | None,
    order: list[str],
) -> tuple[int | str | None, str, str, list[tuple[Any, Mapping[str, Any]]], list[tuple[Any, ...]]]:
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

    return (
        code,
        out.getvalue(),
        err.getvalue(),
        [(c.args, c.kwargs) for c in run_mock.call_args_list],
        [c.args for c in exec_mock.call_args_list],
    )


def _recorder(order: list[str], name: str, effect: BaseException | None) -> Callable[..., None]:
    def record(*args: Any, **kwargs: Any) -> None:
        order.append(name)
        if effect is not None:
            raise effect

    return record
