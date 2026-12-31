# Design Document

## Overview

After a successful `aws sso login`, the Launcher calls `time.sleep(1)` before it replaces itself with the MCP proxy. The change is confined to `main()` in `src/aws_agent_toolkit_auth/cli.py`, plus one import and one constant.

Key decisions:

* **Delay only after a successful login.** The sleep sits inside the branch that runs the Sign_In_Process, after the non-zero return code check. A valid SSO_Cache skips the branch, so it skips the delay (Requirement 2). A failed or interrupted sign-in returns before the sleep (Requirement 3).
* **Standard library `time.sleep`.** The project uses the standard library only at runtime, so no dependency is added.
* **Fixed constant, no CLI flag.** The request asks for 1 second. A flag would be speculative.
* **Interrupt handling matches the sign-in step.** A `KeyboardInterrupt` during the sleep prints an error and returns 130, the same as an interrupted sign-in (Requirement 4).
* **Tests patch `time.sleep`.** Without the patch every existing test that triggers a login would wait one real second. The shared test helper patches it and records the call order.

## Architecture

```mermaid
flowchart TD
    A[main] --> B{SSO cache valid?}
    B -- yes --> F[execvpe MCP proxy]
    B -- no --> C[run aws sso login]
    C --> D{return code 0?}
    D -- no --> E[error and exit]
    D -- yes --> G[sleep 1 second]
    G --> F
```

## Components and interfaces

### Constant

```python
POST_LOGIN_DELAY_SECONDS: float = 1.0
```

Defined in the constants section of `cli.py`.

### Changes to `main`

```python
try:
    time.sleep(POST_LOGIN_DELAY_SECONDS)
except KeyboardInterrupt:
    _error("wait after sign-in was interrupted.")

    return 130
```

The block goes after the `result.returncode != 0` check and inside the `if not _cache_is_valid(...)` branch. `import time` is added to the imports.

### Test helper

`run_main` in `tests/_helpers.py` patches `aws_agent_toolkit_auth.cli.time.sleep`. It appends `"sleep"` to `RunResult.order` and records the argument in a new `sleep_calls` field. A new optional `sleep_effect` parameter lets a test raise `KeyboardInterrupt`.

## Data models

No new data models. `RunResult` gains `sleep_calls: list[float]`.

## Error handling

| Situation                  | Behavior                                       |
|----------------------------|------------------------------------------------|
| Sign-in returns non-zero   | Existing error message and exit code, no sleep |
| Sign-in interrupted        | Existing exit code 130, no sleep               |
| Interrupt during the sleep | Error message on standard error, exit code 130 |
| SSO cache valid            | No sign-in and no sleep                        |

## Testing strategy

Property-based testing does not fit. The behavior is a single fixed side effect with a handful of branches, and varying inputs does not exercise new behavior. The existing property tests keep running and cover the unchanged paths. Use example-based tests with the patched `time.sleep`.

| Requirement | Test                                                                                       |
|-------------|--------------------------------------------------------------------------------------------|
| 1.1, 1.2    | Login returns 0: `sleep` is called once with 1 second, and the proxy is started afterwards |
| 1.3         | `order` is `["run", "sleep"]` followed by the exec call                                    |
| 2.1         | Valid cache: `sleep_calls` is empty                                                        |
| 3.1         | Login returns non-zero: `sleep_calls` is empty and no exec call                            |
| 3.2         | Login raises `KeyboardInterrupt`: code 130, `sleep_calls` is empty, no exec call           |
| 4.1         | `sleep_effect=KeyboardInterrupt()`: code 130 and no exec call                              |
