# Implementation Plan

## Overview

Tasks run in order. First add test isolation for `~/.aws`, then write an exploration test that fails on the unfixed code, then record preservation tests that pass on the unfixed code, then implement the cache check in `cli.py`, then run the full suite.

## Tasks

* [x] 1. Add test isolation to the run helper
  * [x] 1.1 Extend `run_main` in `tests/_helpers.py` with optional `config_text`, `cache_files`, and `now` parameters
    * Write them into a temporary home directory, patch `HOME` and `AWS_CONFIG_FILE` with `mock.patch.dict(os.environ, ...)`, and default to an empty temporary home so existing tests never read the real `~/.aws`
    * _Requirements: 2.1, 2.2, 3.5_
  * [x] 1.2 Add helper functions that build a config file for an `sso_session` profile and a legacy `sso_start_url` profile, and write a cache file named by SHA-1 hex digest with a given `expiresAt`
    * _Requirements: 2.6, 2.7_

* [x] 2. Write the bug condition exploration test (before the fix)
  * [x] 2.1 Write the property test for Property 1 in `tests/test_prop_cache_skip.py`
    * For generated session names, start URLs, and future `expiresAt` values, assert `run_calls` is empty and `exec_calls` has length 1
    * Run on the unfixed code and confirm it fails because login still runs; record the counterexample
    * **Property 1: Bug Condition - A valid cache skips login**
    * **Validates: Requirements 1.1, 1.2, 2.1**

* [x] 3. Write preservation tests (before the fix)
  * [x] 3.1 Write the property test for Property 6 covering the login-runs path
    * Generate profiles with no cache and with expired caches; assert the exit code, login command, proxy command, `AWS_PROFILE`, `AWS_REGION`, and empty standard output match the current behavior
    * Run on unfixed code and confirm it passes
    * **Property 6: Preservation - Everything outside the skip decision is unchanged**
    * **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
  * [x] 3.2 Confirm the existing `tests/test_cli.py` examples and `test_prop_*.py` files pass on unfixed code with the isolated helper
    * _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

* [x] 4. Implement the cache check in `src/aws_agent_toolkit_auth/cli.py`
  * [x] 4.1 Add `_config_path`, `_cache_key`, `_parse_expiry`, and `_cache_is_valid` as private functions
    * Use `configparser` (with `interpolation=None`, `strict=False`), `hashlib.sha1`, `json`, and `datetime`; never raise from the check; prefer `sso_session` over `sso_start_url`; treat `expiresAt` equal to now as expired
    * _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_
  * [x] 4.2 Call `_cache_is_valid` in `main` after executable resolution and before login, and skip the login block when it returns True
    * Leave the login failure, interrupt, and proxy start code unchanged
    * _Requirements: 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 3.5, 3.6, 3.7_
  * [x] 4.3 Add one sentence to the README usage section stating that sign-in is skipped while the cached token is valid
    * _Requirements: 2.1_
  * [x] 4.4 Verify the exploration test now passes
    * Re-run `tests/test_prop_cache_skip.py` Property 1 without changing it
    * **Property 1: Bug Condition - A valid cache skips login**
    * **Validates: Requirements 1.1, 1.2, 2.1**
  * [x] 4.5 Verify the preservation tests still pass
    * Re-run the tests from task 3 without changing them
    * **Property 6: Preservation - Everything outside the skip decision is unchanged**
    * **Validates: Requirements 3.1, 3.3, 3.4, 3.5**

* [x] 5. Add the remaining fix-checking tests
  * [x] 5.1 Add Property 2 to `tests/test_prop_cache_skip.py`: absent or expired cache runs login once, then the proxy
    * **Property 2: Absent or expired cache runs login**
    * **Validates: Requirements 2.2, 2.3**
  * [x] 5.2 Write `tests/test_prop_cache_unusable.py` for Property 3: corrupt cache contents and unresolvable profiles run login without raising
    * **Property 3: Unusable cache runs login**
    * **Validates: Requirements 2.4, 2.5**
  * [x] 5.3 Write `tests/test_prop_cache_key.py` for Property 4: file name equals the SHA-1 hex digest reference, and `sso_session` wins over `sso_start_url`
    * **Property 4: Cache key derivation**
    * **Validates: Requirements 2.6, 2.7**
  * [x] 5.4 Write `tests/test_prop_expiry.py` for Property 5: timestamp round trip for the `Z` and `UTC` suffix forms
    * **Property 5: Timestamp round trip**
    * **Validates: Requirements 2.1, 2.3**
  * [x] 5.5 Add example tests to `tests/test_cli.py`
    * Expiry exactly equal to now runs login; the `default` profile resolves from the `[default]` section; a valid cache for a different session does not skip login; the missing-executable path (127) reads no config or cache file
    * _Requirements: 2.3, 2.5, 3.3_
  * [x] 5.6 Extend `test_prop_env` and `test_prop_stdout` to the skip path
    * _Requirements: 3.5_

* [x] 6. Checkpoint: run the full verification workflow
  * Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run zuban check src/`, and `uv run tryke test`; all must pass with zero diagnostics

## Notes

* The design keeps the check strict: no safety margin before `expiresAt`, and no use of the refresh token. An expired access token for a refreshable session still runs `aws sso login`.
* Any parse or I/O failure in the check falls back to running login, which matches the pre-fix behavior.
* Property tests use `hypothesis` with at least 100 examples each.
* Tests never touch the real `~/.aws`; the helper points `HOME` and `AWS_CONFIG_FILE` at a temporary directory.
