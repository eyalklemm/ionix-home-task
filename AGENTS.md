# AGENTS.md

Coding conventions for every agent working in this repo. Python only. Follow them when writing
code and when reviewing it.

## Project Structure
```
project/        the Python package (import as `project.<...>`)
  lib/          shared, reusable code: models, clients, helpers. No feature logic.
  impl/         feature implementations. Imports from lib; lib never imports from impl.
tests/          pytest tests, one `test_<source_file>.py` per source file
setup/          requirements files, generated from uv.lock by `setup/export_requirements.sh`
pyproject.toml  source of truth for dependencies. Add them with `uv add`, never edit by hand.
```
* Dependencies live in `pyproject.toml`. After changing them, run `setup/export_requirements.sh`
  and commit the regenerated `setup/requirements*.txt`.
* Put new code in `project/impl/` (or `project/lib/` if more than one feature will use it).
  Add the empty `__init__.py` for every new package folder.

## Clean, Readable Code (highest priority)
Readable code is the most valued quality here. Code should be easy to follow and read like a
story: a reader sees what happens, in order, without decoding anything. When readability and
cleverness or brevity conflict, choose readability.

**Names**
* Name things for what they mean, not what they are. `overdue_invoices` beats `data`, `lst`,
  `res`, `tmp` or `x`. No single-letter names except a short loop index or a comprehension
  variable.
* Functions are verbs that say what they do: `fetch_active_users`, `parse_config`,
  `is_expired`. A reader should know what a function does and returns without opening it.
* Booleans read as a question: `is_valid`, `has_access`, `should_retry`.
* Use one word per concept across the codebase (don't mix `fetch`, `get`, `load` and `retrieve`
  for the same idea).
* A name that needs a comment to explain it is the wrong name. Rename it.
* Don't abbreviate unless the abbreviation is universal (`id`, `url`, `http`).
* No magic numbers or strings. Give them a named constant: `MAX_RETRIES = 3`.

**Structure: read top to bottom like a story**
* A function does one thing, at one level of abstraction. A high-level function reads as a short
  list of steps, each a call to a well-named helper:
  ```python
  def process_order(*, order_id: str) -> Receipt:
      order = load_order(order_id=order_id)
      validate_stock(order=order)
      payment = charge_customer(order=order)
      return create_receipt(order=order, payment=payment)
  ```
* Keep functions short (about 15 lines). If a body has several steps, extract each into a named
  helper. The helper's name replaces a comment.
* Few parameters (3 or fewer is a good target). Group more into a model or dataclass.
* Avoid deep nesting. Use early returns and guard clauses to handle the edge cases first, so the
  main path stays flat and on the left.
* Put a function's helpers directly below it, in the order they are called, so the file reads
  top-down.
* Name intermediate values instead of chaining long expressions. Prefer
  `is_eligible = age >= MIN_AGE and has_consent` over a condition spread over one `if` line.
* Prefer plain, obvious code over tricks (nested comprehensions, one-liners with several
  conditions, clever operator use).
* Delete dead code and unused names. Don't leave commented-out code.

**Comments**
* Good names and small functions replace most comments. Add a comment only for the why: a
  non-obvious constraint, a business rule, or a workaround.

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

## Concurrency, Race Conditions and Idempotency
Think about these whenever code touches shared state or does more than one write. Walk each flow
twice: as two requests running at the same time, and as a failure right after each step followed by
a retry with the same input.

**Race conditions**
* A race happens when the result depends on the order of two things running at once. The classic
  case is check-then-act: read a value, decide, then write. Another caller can change the value
  between the read and the write.
* Make the check and the write one atomic step. Use a lock for shared in-memory state, and for
  a database or other store use a conditional write, a unique constraint, or a transaction.
  Don't rely on a separate "does it exist?" read before the write.
* Read your own writes: a read right after a write may return stale data on an eventually
  consistent store. Ask for a strongly consistent read where the code depends on it.
* Keep shared mutable state to a minimum. Prefer passing values in and returning results over
  global or module-level state.
* Write order: a failure between two writes must leave a valid state that a retry completes. Do the
  write that makes the change visible or final last.

```python
# Bad: two callers can both pass the check and both insert
if not exists(key=key):
    insert(key=key, value=value)

# Good: the store enforces it atomically, and the loser gets a clear error
insert_if_absent(key=key, value=value)   # raises ItemAlreadyExistsError
```

**Threads and parallel work**
* Use threads to speed up I/O-bound work (network calls, disk, DB queries) that is independent per
  item. Use `concurrent.futures.ThreadPoolExecutor` with a bounded `max_workers`. Don't spawn
  one thread per item without a limit.
* Threads don't speed up CPU-bound Python code. Use `ProcessPoolExecutor` for that, or don't
  parallelize it.
* Only parallelize work that is independent. If the items share state, protect it with a
  `threading.Lock`, or have each worker return its result and merge in the main thread.
* Collect results with `as_completed` or `executor.map`. Handle each future's exception
  explicitly so one failed item doesn't silently vanish or discard the others.
* Put retries and timeouts on each single call inside the worker, not around the whole batch.
* Use `with` for executors and locks so they always clean up.
* Don't mutate a shared list or dict from several threads without a lock. Prefer returning values.

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_all(*, ids: list[str]) -> dict[str, Item]:
    results: dict[str, Item] = {}
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(fetch_one, item_id=i): i for i in ids}
        for future in as_completed(futures):
            results[futures[future]] = future.result()   # re-raises that item's error
    return results
```

**Idempotency**
* An operation is idempotent when running it twice gives the same final state as running it once.
  It matters wherever a retry, a duplicate message, a double click, or two concurrent callers can
  repeat it: creating records, charging or sending something, publishing events, queue consumers.
* It isn't needed everywhere. A pure read or a plain overwrite is already safe. Add it where
  repeating the operation would cause harm (duplicate rows, double charges, repeated emails).
* Techniques:
  * Base the follow-up write on the stored state ("make sure X holds for what the row has now"),
    not on "this request changed something". A retry then finishes unfinished work.
  * Use a caller-supplied idempotency key, or a natural unique key, and store it. A repeated
    key returns the first result and does nothing else.
  * Use upsert or a conditional write instead of insert-then-update.
  * Skip a side effect (email, event) when the state is already right.
* Retry safety and idempotency go together: only retry an operation that is idempotent or
  that is guarded by an idempotency key.

## Testing
Plain pytest. No cloud, no external services, no special test environment.

* Use pytest only. Run all tests with `pytest`, one file with `pytest tests/test_x.py`, one test
  with `pytest tests/test_x.py::test_name`.
* Use plain `assert`: `assert result == expected`.
* Put tests in `tests/`, in files named `test_<source_file>.py`. Name each test after its
  scenario: `test_parse_config_missing_key`.
* Test the success path, the failure path (`with pytest.raises(SomeError):`), and edge cases.
* Use `@pytest.mark.parametrize` to run one test over several inputs, with descriptive `ids=[...]`:
  ```python
  @pytest.mark.parametrize(
      "value, expected",
      [("5", 5), ("0", 0)],
      ids=["positive", "zero"],
  )
  def test_parse_int(value: str, expected: int) -> None:
      assert parse_int(value=value) == expected
  ```
* Use the built-in `tmp_path` fixture when a test needs a temp file or folder.
* Mock only what you must (network calls, time, randomness). Use `monkeypatch` or
  `unittest.mock.patch`, and patch it where the code under test uses it.
* Keep tests small: one behavior per test.

## Design Decisions
Use this when asked to design something, or when an initial high-level design or architecture
choice is needed. It is for the design and understanding stage only. Don't use it for every
implementation answer, bug fix or small change.

State each significant decision in one short sentence per part, in this order:

1. **The choice.** "I'll use X."
2. **The gain.** "That gives us A."
3. **The cost.** "It costs us B."
4. **The reason.** "I accept B because of requirement R."
5. **The alternative.** "If R changed, I'd use Y."

Parts 4 and 5 carry the signal. They tie the decision to a requirement and show that another
option was considered. Parts 1 to 3 alone are a comparison, not a decision.

Example:
* **Choice:** a cache in front of the database.
* **Gain:** most reads skip the database, so reads are fast.
* **Cost:** a window where a user can see stale data.
* **Reason:** the feed may be a few seconds behind.
* **Alternative:** for account balances, no cache.

Rules
* Write it in short, plain words. One sentence per part, no long essays.
* Cover only the decisions that matter: storage, sync vs async, consistency, API style, how to
  split the work. Skip trivial choices.
* Name the requirement the decision depends on. If a requirement is unknown, say so and state the
  assumption (see MVP Delivery).
* Always give a real alternative and the condition that would flip the decision. Never write
  "none".
* Record the final decisions in the README under "Design decisions", in the same five parts.

## MVP Delivery
For a short feature or MVP task, ship the smallest thing that works, and prove it.
* **Scope.** Build only what the requirements state. No extra features, config options or
  abstractions "for later". Put skipped ideas in a "Next steps" list in the README.
* **Requirements first.** Before coding, list the requirements and any ambiguities. Write the
  assumptions you made in the README. A documented assumption beats a silent guess.
* **Definition of done.**
  * A fresh clone works with `uv sync && uv run pytest`.
  * The main flow and at least one failure path have tests.
  * The feature was actually run, not only unit-tested.
  * The README says how to run it, the key design decisions with their trade-offs, and next steps.
* **Verify before claiming done.** Run the tests and the feature, and report the real output.
  Never write "should work".
* **Public repo hygiene.** Never commit secrets, `.env` files, tokens or personal data. Read config
  from environment variables and fail visibly when a required one is missing. Keep commits small
  with clear messages.
* **Readability.** Follow "Clean, Readable Code" above. It outranks speed of delivery and
  brevity.
* **Dependencies.** Add a package only when the standard library can't do the job, and say why in
  the commit message.

## Agent Behavior
* Open PRs as draft.
* When reviewing a PR, only use review event `COMMENT`. Never approve or request changes.
  Show the comments to the user and wait for explicit approval before posting.
* Check which identity `gh` is logged in as before any write (PR, comment, issue). Never write as
  an account the user didn't intend.
* Don't guess credentials. Don't fabricate substitutes for a missing service: stop and report.
* Prefer the `gh` CLI over a GitHub MCP server.
