# AGENTS.md

Coding conventions for every agent working in this repo. Python only. Follow them when writing
code and when reviewing it.

## Imports
* All imports at the top of the file. No lazy imports inside functions, except to break a circular
  import or to avoid loading a heavy SDK at module load. Then add an inline comment with the reason.
* Group imports: stdlib, third-party, local, separated by blank lines.
* `__init__.py` is empty: package marker only, no re-exports, no code, no docstring.
* Never rely on transitive dependencies. Every directly imported third-party package is listed in
  the requirements file, with a pinned version.

## Type Hints
* Type every function argument and return value.
* Use complete generics: `list[str]`, not bare `list`.
* Use modern syntax: `str | None`, `list[str]`, `dict[str, Any]`. Never `Optional`, `List`, `Dict`.
* Type class attributes in `__init__`.
* Use `Protocol` for interfaces, `TypeVar` and `Generic` for generics.
* Skip `-> None` on `__init__`. Pass-through `*args, **kwargs` wrappers can stay untyped.
* Put type aliases for complex types at module level.

## Function Arguments and Return Values
* Call functions with keyword arguments (`foo(name=name)`), not positional.
* Use descriptive parameter names.
* Don't return a tuple of 3 or more values. Return a `dataclass` so each value is named.
* If a model already groups the values, return or pass the model, not its unpacked parts.
* When two helpers differ only by one extra input and share a failure policy, keep one function and
  make that input required (callers pass `None` when absent). No default, no second name.
* Design a Protocol or API around the distinct operations the caller performs (`do_x()`, `do_y()`),
  not one generic method that takes a payload and branches on its type or a `dict`.

## Pydantic
Pydantic turns untyped data (JSON, a request body, a DB row, a config file) into a typed Python
object, and rejects the data if it doesn't match. Use Pydantic v2.

**Why:** the data is checked once, at the edge of the system. After that, the rest of the code can
trust the types and doesn't need `isinstance` checks or `dict.get(...)` guesses.

**Define a model** by subclassing `BaseModel` and declaring typed fields:
```python
from pydantic import BaseModel, Field

class User(BaseModel):
    id: str
    email: str
    age: int = Field(ge=0)          # constraint: must be >= 0
    nickname: str | None = None     # optional field, defaults to None
    tags: list[str] = Field(default_factory=list)   # mutable default, never `= []`
```

**Parse and validate** incoming data by building the model from it:
```python
user = User(**payload)                 # from keyword arguments
user = User.model_validate(payload)    # from a dict
user = User.model_validate_json(raw)   # from a JSON string
```
If the data is wrong (missing field, wrong type, constraint broken) Pydantic raises
`ValidationError`. Catch it at the boundary where the data comes in, and turn it into a clear
error for the caller. Don't catch it deeper in the code.
```python
from pydantic import ValidationError

try:
    user = User.model_validate(payload)
except ValidationError as e:
    logging.warning("Invalid user payload", extra={"errors": e.errors()})
    raise BadRequestError("Invalid user payload") from e
```

**Serialize** with `model_dump` (to a dict) or `model_dump_json` (to a JSON string):
```python
user.model_dump(exclude_none=True)   # drops fields that are None
user.model_dump_json()
```
Never use the old v1 methods `dict()`, `json()`, `parse_obj()`, `parse_raw()`.

**Rules**
* Use a `BaseModel` for data that crosses a boundary: API requests and responses, stored records,
  config, messages. Use a plain `dataclass` for small internal values that are never parsed from
  outside (for example a function's multi-value return).
* Annotate every field. No bare `dict` or `Any` when the shape is known. Make it a nested model.
* A field with a sensible default, or that may be absent, is optional (`X | None = None`). Don't
  make fields required just because they are usually present.
* Use `Field(...)` for constraints (`ge`, `le`, `min_length`, `pattern`) instead of checking them
  by hand later.
* Use an Enum for a field with a fixed set of values, not a free `str`.
* Put custom checks in `@field_validator` (one field) or `@model_validator` (several fields).
  Keep validators small, and have them raise `ValueError`.
* Never use a mutable default like `= []` or `= {}`. Use `Field(default_factory=list)`.
* Serialize with `model_dump(exclude_none=True)`, never `dict()`.
* Handle `ValidationError` explicitly at the boundary. Never swallow it with a bare `except`.
* Models are data only. Keep business logic and I/O out of them.
* Share a model through a `models.py` file, not by copying it between modules.

## Enums and Constants
* Enums are string-based, with UPPERCASE values and descriptive names:
  ```python
  from enum import Enum

  class Status(str, Enum):
      ACTIVE = "ACTIVE"
      DISABLED = "DISABLED"
  ```
* Constants are UPPERCASE. Group related constants in an Enum. Document purpose and units.

## Schema Migrations
* Rename misleading legacy field names in the same change that changes the type.
* Migration shims raise on an unexpected input shape. They never silently return it.

## Error Handling
* Create specific exception classes. Write descriptive messages with context.
* Catch the narrowest exception. Log it with context, then handle it or re-raise.
* Include a stack trace for unexpected errors.
* Return `bool` only when `False` is a recoverable outcome the caller may retry (for example a
  compare-and-set mismatch). If every caller would turn `False` into a `raise`, the function raises
  itself.
* Fail visibly. No silent fallbacks that hide a config bug (`name = get_name() or "default"`).
  Don't wrap code that cannot fail in `try/except`.
* When a change removes a source of exceptions, remove the `try/except` that caught it too.

## Logging
* Use the root logger: `import logging`, then `logging.info("msg", extra={...})`.
* Never create module-level loggers with `logging.getLogger(__name__)`.
* Put context in every message: ids, values, the operation being done.
* No `print`.

## Retries and Backoff
* Put the retry decorator (`@backoff.on_exception` and similar) on the smallest single I/O call,
  never on a method that contains a loop, pagination or a parallel fan-out. Otherwise one
  transient failure restarts all the work and discards sibling results.
* Retry per page, or per key inside the fan-out.
* Make multi-step writes retry-safe: a failure between two writes must leave a state that a retry
  completes.

## Context Managers and Decorators
* Use `with` for files, connections, locks, tracing spans and any other resource.
* Decorators handle cross-cutting concerns only. Use `functools.wraps`.

## Structure and Refactoring
* When sibling modules share data models, move them to a dedicated `models.py`.
* Follow the pattern the codebase already uses for a similar problem, unless that pattern is
  flawed.
* After centralizing code, delete pass-through shims. Consumers import from the new location.
* Fix the source of a wrong value, not the check downstream that catches it.

## Documentation
* No file headers and no module-level docstrings. A file starts with imports or code.
* One-line docstrings for classes and functions. Types belong in hints, so no Args, Returns or
  Raises sections.
* Expand a docstring only for non-obvious behavior, a complex algorithm, a public API that needs an
  example, or a Protocol. Write it as one flowing block, not a summary line, a blank line and a
  detail block.
* Comments explain why, never what. Don't restate the code.
* Never mention the current PR, stage, ticket or work item in a comment. It rots.

## Testing
* Use pytest only.
* `import pytest_check as check` and use it for every check: `check.equal`, `check.is_true`,
  `check.is_in`, `check.is_instance`, `check.not_equal`, `check.is_not_none`, `check.greater`.
  Use plain `assert` only where the test cannot continue after that line.
* Use `@pytest.mark.parametrize` for multiple scenarios, always with descriptive `ids=[...]`.
* Mark long-running or integration tests with `@pytest.mark.nightly`.
* Mock cloud and external resources, but don't over-mock. Mock at the right level: patch the
  dependency at the call site instead of rebuilding real infrastructure objects.
* `with patch(...)` only mocks inside its block. A helper that patches, builds an object and returns
  it leaves the test running against the real dependency. Use the `@patch` decorator, a fixture, or
  pass collaborators in as constructor arguments.
* Use `tempfile.TemporaryDirectory()` when a test needs a temp dir.
* Keep test data in JSON files under `tests/resources/`, split into valid and invalid cases.
* The tests folder mirrors the source folder. `pkg/handlers/data_handler.py` is tested in
  `tests/pkg/handlers/test_data_handler.py`. Name test files `test_<source_file>.py`, or
  `test_<source_file>_<feature>.py` when tests span files.
* Name test functions after the scenario: `test_parse_config_missing_key`.
* Test success and failure paths, edge cases and boundaries. Keep tests small and atomic.

## Agent Behavior
* Open PRs as draft.
* When reviewing a PR, only use review event `COMMENT`. Never approve or request changes.
  Show the comments to the user and wait for explicit approval before posting.
* Check which identity `gh` is logged in as before any write (PR, comment, issue). Never write as
  an account the user didn't intend.
* Don't guess credentials. Don't fabricate substitutes for a missing service: stop and report.
* Prefer the `gh` CLI over a GitHub MCP server.
