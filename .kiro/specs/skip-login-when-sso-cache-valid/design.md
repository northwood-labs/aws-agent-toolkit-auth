# Skip Login When SSO Cache Is Valid Bugfix Design

## Overview

`main` in `src/aws_agent_toolkit_auth/cli.py` always runs `aws sso login --profile <profile>` before `os.execvpe` starts the proxy. The fix adds a cache check ahead of the login call. The check resolves the profile to its SSO session name (or legacy start URL) from the AWS config file, derives the cache file name the AWS CLI uses, reads `expiresAt`, and compares it with the current time. Login runs only when the check says the cache is absent, expired, or unusable. Every uncertain case falls back to running login, which is today's behavior.

Key decisions:

* Standard library only: `configparser`, `hashlib`, `json`, `datetime`, `pathlib`.
* The decision logic is pure functions that take paths and a `now` value, so tests need no real `~/.aws` and no real clock.
* The check never raises. Any `OSError`, `ValueError`, `KeyError`, `TypeError`, or `configparser.Error` means "not valid", so login runs.
* Expiry is strict: the cache is valid only when `expiresAt > now`. No safety margin is added, as requested.
* A refreshable session (an `sso-session` profile with a `refreshToken` in the cache) can have an expired access token that the AWS CLI would refresh silently. This fix does not use the refresh token. An expired `expiresAt` runs `aws sso login`, exactly as the requirement states.

## Glossary

* **Bug_Condition (C)**: A cache file exists for the profile's SSO session or start URL, it is readable, and its `expiresAt` is later than now. Under this condition the launcher must not run `aws sso login`.
* **Property (P)**: When C holds, `subprocess.run` is not called and `os.execvpe` is called once. When C does not hold, `subprocess.run` is called once with the login command, followed by `os.execvpe` on success.
* **Preservation**: All behavior outside the skip decision: argument parsing, missing-executable handling, login failure and interrupt handling, proxy command and environment, exit codes.
* **SSO cache directory**: `~/.aws/sso/cache`, where AWS CLI v2 stores one JSON file per session.
* **Cache key**: The SHA-1 hex digest of the `sso_session` name, or of `sso_start_url` for legacy profiles. The cache file is `<key>.json`. Source: [Configuring IAM Identity Center authentication with the AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/sso-configure-profile-token.html), which states the file name is based on the session name (or on the start URL for legacy configuration).
* **AWS config file**: `$AWS_CONFIG_FILE` if set, otherwise `~/.aws/config`.

## Bug details

### Bug condition

The bug triggers on every launch where a valid cache exists, because `main` has no cache check. The failure is unconditional: the launcher calls `subprocess.run(_login_command(aws, profile))` whenever both executables are found.

```text
FUNCTION isBugCondition(input)
  INPUT: input of type { profile, configFile, cacheDir, now }
  OUTPUT: boolean

  key := cacheKey(input.profile, input.configFile)
  RETURN key is not null
         AND file (input.cacheDir / key + ".json") is readable JSON
         AND parse(file.expiresAt) > input.now
END FUNCTION
```

### Examples

* Profile `dev` has `sso_session = work`. `~/.aws/sso/cache/<sha1("work")>.json` has `expiresAt` one hour ahead. Current: browser sign-in opens. Expected: proxy starts immediately.
* Legacy profile `old` has only `sso_start_url`. The cache file `<sha1(start_url)>.json` is valid. Current: sign-in runs. Expected: skipped.
* Cache file exists but `expiresAt` is ten minutes ago. Both current and expected: sign-in runs.
* No cache file. Both: sign-in runs.
* Cache file contains `not json`. Expected: sign-in runs (not a crash).

## Expected behavior

For any input where `isBugCondition` holds, the fixed `main` does not call `subprocess.run` and calls `os.execvpe` once with the unchanged proxy command and environment. For any input where it does not hold, `main` behaves as it does today: it runs login once, then starts the proxy. Properties 1 to 6 below state this formally.

## Hypothesized root cause

1. `main` never inspects the AWS SSO cache. The login call is unconditional (`cli.py`, the `subprocess.run(_login_command(...))` line).
2. The launcher has no code that reads `~/.aws/config` or `~/.aws/sso/cache`, so it cannot know whether a valid token exists.

No other cause is plausible. The login command itself, the proxy start, and the environment construction are correct.

## Correctness properties

### Property 1: Bug condition - a valid cache skips login

_For any_ profile configured with `sso_session` or legacy `sso_start_url`, and any cache file at the derived path whose `expiresAt` is later than the injected current time, `main` shall not run `aws sso login` and shall start the proxy once.

**Validates: Requirements 1.1, 1.2, 2.1.**

### Property 2: Absent or expired cache runs login

_For any_ resolvable profile where the cache file is missing, or its `expiresAt` is equal to or earlier than the current time, `main` shall run `aws sso login` exactly once and then start the proxy.

**Validates: Requirements 2.2, 2.3.**

### Property 3: Unusable cache runs login

_For any_ cache file content that is not valid JSON, is not a JSON object, lacks `expiresAt`, or has an `expiresAt` that is not a parseable timestamp, and _for any_ profile that cannot be resolved to a session name or start URL, the check shall return "not valid" without raising, and `main` shall run `aws sso login`.

**Validates: Requirements 2.4, 2.5.**

### Property 4: Cache key derivation

_For any_ session name or start URL, the cache file name shall equal `hashlib.sha1(value.encode("utf-8")).hexdigest() + ".json"`, and _for any_ profile that defines both `sso_session` and `sso_start_url`, the key shall be derived from the `sso_session` name.

**Validates: Requirements 2.6, 2.7.**

### Property 5: Timestamp round trip

_For any_ timezone-aware UTC datetime at second precision, formatting it as `YYYY-MM-DDTHH:MM:SSZ` and parsing it with the launcher's parser shall return an equal datetime. The parser shall also accept the older `YYYY-MM-DDTHH:MM:SSUTC` form.

**Validates: Requirements 2.1, 2.3.**

### Property 6: Preservation - everything outside the skip decision is unchanged

_For any_ input where `isBugCondition` is false, the fixed `main` shall produce the same exit code, standard output, standard error, login command, proxy command, and proxy environment as the original. _For any_ input at all, argument validation, the missing-executable path (127, before any cache access), login failure codes, and the proxy environment (`AWS_PROFILE`, `AWS_REGION`) shall be unchanged.

**Validates: Requirements 3.1, 3.3, 3.4, 3.5.**

## Fix implementation

### Changes required

File: `src/aws_agent_toolkit_auth/cli.py`. No new dependencies and no new modules; the added code is under 50 lines of functions and constants, in the existing sections.

Private functions, added before `main`:

```python
def _config_path(env: Mapping[str, str]) -> Path:
    """
    Return $AWS_CONFIG_FILE, else ~/.aws/config.
    """


def _cache_key(config_path: Path, profile: str) -> str | None:
    """
    Resolve the profile to sha1(sso_session) or sha1(sso_start_url).

    Reads section "profile <name>" (or "default" for the profile named
    default). If sso_session is present, hash it. Otherwise hash
    sso_start_url. Return None when the file, section, or keys are absent
    or the file cannot be parsed.
    """


def _parse_expiry(value: object) -> datetime | None:
    """
    Parse expiresAt. Accept an ISO 8601 string with a Z suffix, an offset,
    or the older UTC suffix. Return an aware UTC datetime, or None.
    """


def _cache_is_valid(config_path: Path, cache_dir: Path, profile: str, now: datetime) -> bool:
    """
    Return True only when the cache file exists, parses as a JSON object,
    and expiresAt is later than now. Never raises.
    """
```

In `main`, after the `aws`/`uvx` resolution and before login:

```python
if not _cache_is_valid(_config_path(os.environ), _SSO_CACHE_DIR, profile, datetime.now(timezone.utc)):
    # existing try/except around subprocess.run and the returncode check, unchanged
```

Details:

* `configparser.ConfigParser(interpolation=None)` reads the file. Section names are `profile <name>`, or `default` when the profile is `default`. Use `strict=False` so duplicate sections in a real config do not raise. Catch `configparser.Error` and `OSError`.
* `_SSO_CACHE_DIR` is `Path.home() / ".aws" / "sso" / "cache"`, computed inside a helper at call time so tests can set `HOME`.
* `expiresAt` parsing: replace a trailing `Z` or `UTC` with `+00:00`, call `datetime.fromisoformat`, and treat a naive result as UTC. A non-`str` value returns None.
* The AWS CLI error hint printed on login failure is unchanged.
* The README gains one sentence under usage stating that sign-in is skipped while the cached token is valid. The README stays user-facing per existing project preference.

Rejected alternative: call `aws sts get-caller-identity --profile <p>` and treat success as valid. It is simpler and always matches the CLI's view (including token refresh), but it costs a network round trip, can succeed through non-SSO credentials, and does not follow the requested "read the expiration inside the cache file" behavior.

## Testing strategy

Framework: `tryke` with `hypothesis`, per `AGENTS.md`. Property tests run at least 100 examples each. No real `aws`, `uvx`, or `~/.aws` is touched.

### Test isolation

Existing tests call `run_main` without a cache. After the fix they must not read the developer's real `~/.aws`. `tests/_helpers.py::run_main` will gain optional `config_text`, `cache_files`, and `now` parameters. It writes them to a `tempfile.TemporaryDirectory`, patches `HOME` and `AWS_CONFIG_FILE` through `mock.patch.dict(os.environ, ...)`, and patches `aws_agent_toolkit_auth.cli.datetime` only where a fixed clock is needed. With no arguments it uses an empty temporary home, so existing tests keep running the login path and keep passing unchanged.

### Fix checking

* `tests/test_prop_cache_skip.py`: Property 1 and Property 2 against `run_main`, with generated session names, start URLs, and expiry offsets relative to a fixed `now`.
* `tests/test_prop_cache_unusable.py`: Property 3 with generated corrupt contents (arbitrary text, JSON arrays, objects without `expiresAt`, non-string and unparseable `expiresAt`) and unresolvable configs (missing file, missing section, no SSO keys).
* `tests/test_prop_cache_key.py`: Property 4 against a `hashlib` reference, including the both-keys case.
* `tests/test_prop_expiry.py`: Property 5 round trip for both suffix forms.
* `tests/test_cli.py` examples: expiry exactly equal to now runs login; `[default]` profile resolution; a stale file for another session does not satisfy the check.

### Preservation checking

* Existing property tests (`test_prop_order`, `test_prop_login_failure`, `test_prop_env`, `test_prop_stdout`, `test_prop_missing`, `test_prop_parse`, `test_prop_messages`) and `test_cli.py` examples run unchanged against the empty-home default and must pass both before and after the fix. They cover Property 6 for the login-runs path.
* New cases extend `test_prop_env` and `test_prop_stdout` to the skip path: the proxy command, `AWS_PROFILE`, `AWS_REGION`, and empty standard output are identical when login is skipped.
* Missing-executable property gains an assertion that no config or cache file is read before the 127 return.

### Verification

Run in order: `uv run ruff check .`, `uv run ruff format --check .`, `uv run zuban check src/`, `uv run tryke test`.
