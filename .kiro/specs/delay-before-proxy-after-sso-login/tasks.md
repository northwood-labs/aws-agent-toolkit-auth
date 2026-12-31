# Implementation Plan

* [ ] 1. Make the test helper aware of the sleep
  * [ ] 1.1 Patch `aws_agent_toolkit_auth.cli.time.sleep` in `run_main` in `tests/_helpers.py`
    * Add `sleep_calls: list[float]` to `RunResult`, append `"sleep"` to `order`, and accept an optional `sleep_effect` that is raised when set.
    * Use `create=True` on the patch so the helper works before `cli.py` imports `time`.
    * _Requirements: 1.3, 4.1_

* [ ] 2. Add the delay to the launcher
  * [ ] 2.1 Add `import time` and the `POST_LOGIN_DELAY_SECONDS` constant (1.0) to `src/aws_agent_toolkit_auth/cli.py`
    * _Requirements: 1.2_
  * [ ] 2.2 Call `time.sleep(POST_LOGIN_DELAY_SECONDS)` after the successful sign-in check in `main`, and return 130 with an error message on `KeyboardInterrupt`
    * Keep the call inside the branch that runs `aws sso login` so a valid cache skips it.
    * _Requirements: 1.1, 1.3, 2.1, 3.1, 3.2, 4.1_

* [ ] 3. Test the delay
  * [ ] 3.1 Add example tests to `tests/test_cli.py`
    * Login succeeds: one sleep of 1 second, ordered after `run` and before the exec call.
    * Valid cache: no sleep.
    * Login returns non-zero: no sleep and no exec call.
    * Login raises `KeyboardInterrupt`: code 130, no sleep, no exec call.
    * Sleep raises `KeyboardInterrupt`: code 130 and no exec call.
    * _Requirements: 1.1, 1.2, 1.3, 2.1, 3.1, 3.2, 4.1_

* [ ] 4. Checkpoint: run the verification workflow
  * Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run zuban check src/`, and `uv run tryke test`. All must pass.

## Task dependency graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "2.1"] },
    { "id": 1, "tasks": ["2.2"] },
    { "id": 2, "tasks": ["3.1"] },
    { "id": 3, "tasks": ["4"] }
  ]
}
```
