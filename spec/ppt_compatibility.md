# python-prompt-toolkit Compatibility Analysis

**Purpose:** Assess how `blind_prompt_toolkit` (BPT) can serve as an accessible,
screen-reader-friendly, linear-I/O drop-in replacement for
[python-prompt-toolkit](https://github.com/prompt-toolkit/python-prompt-toolkit) (PPT)
when `NO_COLOR` is set or when an application explicitly opts into the accessible runtime.

---

## Background: The NO_COLOR Switching Idea

PPT respects `NO_COLOR` only for **color depth** — it forces `ColorDepth.DEPTH_1_BIT` and
keeps the TUI running, redrawing the screen, moving the cursor. That makes it unusable with
screen readers.

The goal here is: when `NO_COLOR` (or a similar signal) is present, an app's
`prompt(...)` / `confirm(...)` / dialog calls silently route to BPT, which:

- Never redraws the screen
- Never moves the cursor
- Emits plain, sequential lines a screen reader can follow
- Still returns the same Python value (str, bool, list, etc.)

The challenge: PPT has no clean abstract base that defines its "public surface", so a
clean drop-in must be assessed function-by-function.

---

## 1. Conceptual Mapping: PPT → BPT

| PPT API | BPT Equivalent | Notes |
|---|---|---|
| `prompt(msg, ...)` | `FreeTextInput(msg).run(ctx)` | Different call convention (see §4) |
| `PromptSession(...)` | `InteractionContext` + `FreeTextInput` | No 1:1 class yet |
| `confirm(msg)` | `YesNoInput(msg).run(ctx)` | ✅ semantic match |
| `yes_no_dialog(...)` | `YesNoInput` | ✅ linear equivalent |
| `radiolist_dialog(...)` | `ChoiceInput` / `EnumInput` | ✅ close match |
| `checkboxlist_dialog(...)` | `MultiSelectInput` | ✅ close match |
| `input_dialog(...)` | `FreeTextInput` | ✅ close match |
| `message_dialog(...)` | `TextDisplay` / `ctx.say()` | ✅ |
| `button_dialog(...)` | `ChoiceInput` | ⚠️ no direct equivalent |
| `progress_dialog(...)` | ❌ missing | See §2 |
| `ProgressBar` | ❌ missing | See §2 |
| `print_formatted_text(...)` | `ctx.say()` / `TextDisplay` | ⚠️ not standalone |
| `PathCompleter` | `FilePicker` | ✅ semantic match |
| `NestedCompleter` | `TreeNavigator` | ✅ semantic match |
| `WordCompleter` / `FuzzyCompleter` | `ChoiceInput` fuzzy ranking | ✅ baked in |
| `Validator.from_callable(fn)` | `FreeTextInput(validator=fn)` | ⚠️ different interface (see §4) |
| `FileHistory` / `InMemoryHistory` | ❌ missing | No history concept |
| `AutoSuggestFromHistory` | ❌ missing | No suggestion concept |
| `print_container(...)` | ❌ no equivalent | Layout concept is N/A |
| `clear()` | ❌ intentionally absent | Screen clearing is anti-accessible |
| `set_title(...)` | ❌ intentionally absent | |
| `KeyBindings` | ❌ intentionally absent | Screen readers own navigation |
| `Style`, `HTML`, `ANSI`, formatting | ❌ intentionally absent | Verbosity replaces styling |

---

## 2. Missing in BPT — Should Be Added

### 2.1 `ProgressBar` / `ProgressDisplay`
PPT: `ProgressBar` (full TUI widget with formatters).  
Accessible need: print incremental `"Step N of M: label…"` lines.  
API suggestion:
```python
class ProgressDisplay:
    def __init__(self, total: int, title: str = "Progress") -> None: ...
    def update(self, context: InteractionContext, step: int, label: str = "") -> None: ...
    def done(self, context: InteractionContext) -> None: ...
```

### 2.2 `History` (input recall)
PPT: `InMemoryHistory`, `FileHistory`, `DummyHistory` — prior inputs surfaced via up-arrow.  
Accessible need: "type `!N` to reuse input N" or just make re-entry easy.  
At minimum, `InteractionContext` could carry a `history: list[str]` and
`ask()` could recall it with a `!N` or `/recall` command.  
The `DummyHistory` equivalent already implicitly exists (context holds no history now).

### 2.3 `prompt()` / `confirm()` Top-Level Functions
PPT's single-function entry point `prompt("Enter: ")` is the most common usage pattern.
BPT has no equivalent; callers must construct a context first.  
Needed:
```python
def prompt(
    message: str,
    *,
    default: str = "",
    secret: bool = False,
    validator: Callable[[str], bool] | None = None,
    io: BlindIO | None = None,
) -> str: ...

def confirm(message: str, *, default: bool | None = None) -> bool: ...
```
Both create a throwaway `InteractionContext` internally if none is provided.

### 2.4 Async Support (`prompt_async`)
PPT: `PromptSession.prompt_async()` — used in asyncio apps.  
BPT has no async variants. All `run()` methods are synchronous.  
Most accessible apps are CLI tools that don't need async, but the gap should be noted.  
Suggestion: `run_async(context)` co-routine on each `Component`.

### 2.5 `DummyInput` / Injectable IO for Testing
PPT: `DummyInput`, `PipeInput`, `create_pipe_input()` — allows scripted testing.  
BPT: `BlindIO` protocol exists, but there is no pre-built `MockIO` / `ScriptedIO`
that accepts a list of pre-canned responses.  
Needed:
```python
class ScriptedIO:
    """Feed canned responses for unit/integration tests."""
    def __init__(self, responses: list[str]) -> None: ...
```

### 2.6 `AutoSuggest` / Hint Recall
PPT: `AutoSuggestFromHistory` surfaces the most recent matching history entry inline.  
BPT partial equivalent: `hint=` on `ask()` and `help_text=` on components, but no
dynamic suggestion based on prior input.  
Low priority — screen readers can't use inline suggestions anyway — but an
"enter blank to repeat last answer" convention could be documented.

---

## 3. Extra in BPT — No PPT Equivalent (BPT Strengths)

These are things BPT implements that PPT does not, which make BPT **more** useful for
accessible data-entry than PPT even at feature parity:

| BPT Feature | Description |
|---|---|
| `IntegerInput` / `DecimalInput` | Typed numeric input with range validation |
| `NumberRangeInput` | Collects a min/max pair |
| `DateInput` / `TimeInput` / `DateTimeInput` | Natural-language date/time parsing |
| `DurationInput` | Natural-language duration ("2 hours 30 min") |
| `DateRangeInput` | Start/end date collection |
| `TableViewer` | Read-only table with row navigation and filtering |
| `KeyValueViewer` | Structured key/value display |
| `ListViewer` | Paginated list browsing with optional selection |
| `LongTextReader` | Chunked reading of large text (paragraph-by-paragraph) |
| `SearchResultsViewer` | Specialised list for search results |
| `LargeTextInput` | Multi-line text collection (line-by-line, then confirm) |
| `SequentialForm` | Ordered multi-field form with review/edit |
| `NonlinearForm` | Menu-driven form (jump to any field) |
| `Wizard` | Multi-section form pipeline |
| `TreeNavigator` | Hierarchical tree traversal by typed tokens |
| `FilePicker` | Directory-walk file selection |
| `Verbosity` / `VerbosityController` | User-adjustable output verbosity levels |
| `Pager` | Pagination engine for long content |
| `StepBack` / `StepSkip` | Form navigation exceptions |
| `parse_command` / `Command` | Built-in command parser (help, back, quit, etc.) |
| `InteractionContext` | Explicit session container (IO, verbosity, state) |

---

## 4. API Differences (Same Concept, Different Interface)

### 4.1 Entry Point / Call Convention
| | PPT | BPT |
|---|---|---|
| Style | Top-level function call | Object + `.run(context)` |
| Example | `prompt("Name: ")` | `FreeTextInput("Name:").run(ctx)` |
| Context | Implicit / session object | Explicit `InteractionContext` |
| Session | `PromptSession` carries history | `InteractionContext` carries IO + verbosity + state |

PPT is friendlier for one-liners. BPT is more explicit and composable.
**Gap:** No `prompt()` convenience function (see §2.3).

### 4.2 Validator Interface
| | PPT | BPT |
|---|---|---|
| Protocol | `Validator` abstract class with `validate(Document)` | `Callable[[str], bool]` or `Callable[[str], str\|None]` |
| Error reporting | Raises `ValidationError(message=...)` | Returns falsy / error string |
| Dynamic | `DynamicValidator`, `ConditionalValidator` | Not yet present |

BPT's validator is simpler but incompatible. A thin adapter or a shared `Validator` ABC
would bridge the gap.

### 4.3 Choice/Options Format
| | PPT | BPT |
|---|---|---|
| Format | `values: list[tuple[T, str]]` — `(value, label)` | `Choice(label, value, aliases, description, spoken)` |
| Direction | value-first | label-first |
| Rich metadata | No | Yes — aliases, description, spoken text |
| Convenience | Accepts plain strings in `confirm` | `coerce_choices()` normalises str/tuple/Choice |

**Gap:** No bridge that accepts PPT-style `(value, label)` tuples and converts to `Choice`.

### 4.4 Output / IO Abstraction
| | PPT | BPT |
|---|---|---|
| Interface | `Output` ABC, `create_output()` | `BlindIO` protocol, `ConsoleIO` |
| Injection | Per-call `output=` param | Per-session via `InteractionContext(io=...)` |
| Dummy/mock | `DummyOutput` built-in | No pre-built `MockIO` (see §2.5) |

### 4.5 Multiline Input
| | PPT | BPT |
|---|---|---|
| Mechanism | `prompt(multiline=True)` — in-place editor | `LargeTextInput` — line-by-line |
| Termination | `Meta+Enter` or `Escape+Enter` | Blank line or `DONE` keyword |
| Accessible | No (cursor moves inside edit area) | ✅ Yes (sequential lines) |

### 4.6 Password / Secret Input
| | PPT | BPT |
|---|---|---|
| Param | `is_password=True` on `PromptSession` | `secret=True` on `FreeTextInput` |
| Masking | `*` character replacement in TUI | Delegates to `io.prompt(..., secret=True)` |

### 4.7 Dialogs vs Components
PPT dialogs (`yes_no_dialog`, etc.) return an `Application` object — a full TUI application
that must be `.run()`. They draw a visual box, handle keyboard events, and block the terminal.

BPT components return Python values directly from `.run(context)`. No `Application`
wrapper, no TUI lifecycle.

**Implication:** To be a true drop-in, BPT needs shim functions that match PPT's dialog
signatures but internally call the appropriate BPT component.

---

## 5. Towards a Drop-In Shim Layer

To allow an app to write:
```python
import blind_prompt_toolkit.compat.ppt as pt

result = pt.prompt("Your name: ")
ok     = pt.confirm("Continue?")
choice = pt.radiolist_dialog(title="Pick one", values=[("a", "Alpha"), ("b", "Beta")]).run()
```

BPT would need a `compat.ppt` (or `shortcuts`) module that:

1. Provides `prompt(message, *, default="", secret=False, validator=None, io=None) -> str`
2. Provides `confirm(message, *, default=None) -> bool`
3. Provides `yes_no_dialog(...)`, `radiolist_dialog(...)`, `checkboxlist_dialog(...)`,
   `input_dialog(...)`, `message_dialog(...)` — each returning a thin wrapper whose
   `.run()` calls the BPT component and returns the same Python type PPT does.
4. Provides `print_formatted_text(*values, **kw)` — strips formatting, prints to stdout.
5. Converts PPT `(value, label)` tuples to `Choice` objects automatically.
6. Provides `ProgressBar` context manager that prints progress lines.

A shared `InteractionContext` at module level (or lazily created per-call) would avoid
forcing callers to manage context themselves.

---

## 6. NO_COLOR Integration Strategy

PPT checks `NO_COLOR` only in `ColorDepth.from_env()`. No routing to a different backend
happens. BPT should document — and eventually implement — the following:

```python
# In a user's app:
import os
if os.environ.get("NO_COLOR"):
    from blind_prompt_toolkit.compat import ppt as prompt_toolkit
else:
    import prompt_toolkit
```

Or, more ambitiously, a thin meta-package that does this routing automatically.

PPT's `TERM=dumb` / `NO_COLOR` signals are the natural hook points. BPT could also check:
- `NO_COLOR` — disable all color (already a convention)
- `BLIND_PROMPT=1` — explicit BPT opt-in
- `TERM=dumb` — dumb terminal, no cursor control
- `SCREEN_READER=1` — hypothetical explicit signal

---

## 7. Summary: Priority Work Items

| Priority | Item | Section |
|---|---|---|
| 🔴 High | `prompt()` / `confirm()` top-level convenience functions | §2.3 |
| 🔴 High | `compat.ppt` shim module with dialog wrappers | §5 |
| 🔴 High | `ScriptedIO` / `MockIO` for testability | §2.5 |
| 🟡 Medium | `ProgressDisplay` — accessible progress reporting | §2.1 |
| 🟡 Medium | Input `History` (even in-memory recall) | §2.2 |
| 🟡 Medium | PPT-style `(value, label)` tuple coercion in `ChoiceInput` | §4.3 |
| 🟡 Medium | `Validator` ABC compatible with PPT's interface | §4.2 |
| 🟢 Low | `run_async()` coroutine variants on components | §2.4 |
| 🟢 Low | Document `NO_COLOR` / `BLIND_PROMPT` env-var routing convention | §6 |
| 🟢 Low | `AutoSuggest` / repeat-last-answer convention | §2.6 |
