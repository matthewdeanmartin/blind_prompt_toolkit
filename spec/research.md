For adoption, I’d think in **compatibility layers**, not “clone prompt_toolkit.” The winning strategy is probably: **accessible-first core**, then **adapters for the APIs people already use**.

## 1. The hard compatibility target: `prompt_toolkit` itself

`prompt_toolkit` is both a readline replacement and a framework for richer terminal apps: input editing, multiline prompts, completions, validation, syntax highlighting, key bindings, history, styles, layouts, widgets, and full-screen apps. Its docs explicitly position it as a library for “interactive command line and terminal applications,” and as a pure-Python GNU readline replacement that can also build full-screen apps. ([Python Prompt Toolkit][1])

For adoption, the APIs worth mimicking first are:

### Tier 1: simple prompt replacement

This is the surface most libraries and apps casually use:

```python
from prompt_toolkit import prompt

name = prompt("Name: ")
```

Also:

```python
from prompt_toolkit import PromptSession

session = PromptSession()
text = session.prompt("> ")
```

You’d want compatibility for common keyword args:

```python
prompt(
    message="> ",
    default="",
    completer=...,
    validator=...,
    history=...,
    lexer=...,
    style=...,
    multiline=False,
    is_password=False,
    complete_while_typing=True,
    bottom_toolbar=...,
    key_bindings=...,
)
```

This is the **must-have adoption layer**.

### Tier 2: extension interfaces

These are where lots of apps plug in their own behavior:

```python
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.validation import Validator, ValidationError
from prompt_toolkit.history import FileHistory, InMemoryHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style
```

If your library can accept objects shaped like these, you get a lot of reuse. Key bindings are especially important because prompt_toolkit exposes a `KeyBindings` object and decorator-ish API for binding keys like `c-t`. ([Python Prompt Toolkit][2])

### Tier 3: full-screen app model

This is harder, but it is where prompt_toolkit becomes a real TUI-ish framework:

```python
from prompt_toolkit import Application
from prompt_toolkit.layout import Layout
from prompt_toolkit.layout.containers import HSplit, VSplit, Window
from prompt_toolkit.widgets import TextArea, Frame, Button, Dialog
```

Prompt_toolkit’s reference docs center the application/session model around `Application`, `AppSession`, input/output abstractions, layout, buffers, filters, controls, widgets, and rendering. ([Python Prompt Toolkit][3])

For accessibility, this is also where you might deliberately **not** chase exact behavior. Full-screen terminal apps are often bad for screen readers. You might expose a compatible-ish API but render as a linear, screen-reader-friendly interaction model.

## 2. Direct dependents and high-value apps

These are the projects whose expectations matter because they normalize prompt_toolkit patterns.

### IPython / Jupyter console family

IPython adopted prompt_toolkit for its terminal interface, and there have been real compatibility breakages around prompt_toolkit versions. ([GitHub][4])

That means compatibility with IPython-ish expectations matters:

```python
Completer
Validator
PromptSession
history
syntax highlighting
auto-suggest
key bindings
multiline editing
```

You probably do **not** need to become IPython’s terminal backend immediately, but you should study its assumptions.

### ptpython

`ptpython` is the canonical showcase REPL built by the prompt_toolkit author/community; it is described as an advanced Python REPL. ([GitHub][5])

Important compatibility themes:

```text
Python REPL editing
multiline input
completion menus
doc/help panes
syntax highlighting
history search
emacs/vi keybindings
```

### xonsh

`xonsh` has a prompt_toolkit shell backend, and its docs expose prompt_toolkit-specific keybinding customization. ([The Xonsh shell][6])

That means shell-style use cases matter:

```text
incremental completions
shell command editing
custom key bindings
history
prompt rendering
right prompt
multiline command handling
fallback/dumb terminal modes
```

### prompt_toolkit sibling projects

The prompt-toolkit GitHub org includes `ptpython`, `pyvim`, and `pymux`, which indicate the original ambition: REPLs, editors, and terminal multiplexers, not just `input()`. ([GitHub][7])

For your project, though, I’d treat editor/multiplexer compatibility as **inspiration**, not a v1 goal.

## 3. Wrapper libraries you should support

These are maybe more important than prompt_toolkit internals if your goal is adoption.

### Questionary

Questionary is built on prompt_toolkit and provides friendly interactive prompts: text, password, path, confirm, select, checkbox, autocomplete, etc. Its docs describe it as a library for building pretty command-line interfaces, and its prompt types cover common questionnaire-style use cases. ([Lyz Code][8])

You want a compatibility story like:

```python
import accessible_prompt as prompt_toolkit
```

or:

```python
questionary_backend = "accessible"
```

Even better, you could implement a **Questionary-compatible API** directly:

```python
text("Name?").ask()
confirm("Continue?").ask()
select("Pick one", choices=[...]).ask()
checkbox("Pick many", choices=[...]).ask()
path("File?").ask()
```

### InquirerPy

InquirerPy explicitly says it leverages prompt_toolkit and is a reimplementation of PyInquirer with backward-compatible APIs and more customization. ([PyPI][9])

So there are two compatibility targets:

```python
from InquirerPy import inquirer

inquirer.text(message="Name:").execute()
inquirer.select(message="Pick:", choices=[...]).execute()
```

and older PyInquirer-style list-of-question dictionaries:

```python
questions = [
    {"type": "input", "name": "name", "message": "Name:"},
    {"type": "list", "name": "color", "choices": ["red", "blue"]},
]
```

This is a very attractive adoption layer because you can offer accessibility without asking app authors to learn your whole framework.

### PyInquirer legacy

PyInquirer is older and dependency-pinned to old prompt_toolkit versions in ways that caused conflicts for users. ([Stack Overflow][10])

I would not chase its implementation, but I **would** support its question-schema shape because lots of people recognize it from Inquirer.js.

## 4. Adjacent CLI frameworks: cooperate, don’t replace

These are not prompt_toolkit replacements, but people combine them with prompt_toolkit-like libraries.

### Click

Click is a major command-line framework for composable CLIs, options, commands, help, types, and nested commands. ([Click Documentation][11])

Click compatibility means your library should be usable inside a command:

```python
@click.command()
def main():
    name = accessible_prompt("Name: ")
```

Also consider integrating with:

```python
click.echo
click.style
click.confirm
click.prompt
click.Path
click.Choice
```

Maybe provide:

```python
accessible_prompt.click.prompt(...)
accessible_prompt.click.confirm(...)
```

### Typer

Typer is the type-hint-oriented CLI framework. Its docs now say Typer vendors Click as of 0.26.0, rather than depending on it externally. ([Typer][12])

You want a dead-simple Typer story:

```python
@app.command()
def main():
    answer = accessible.select(...)
```

Don’t try to replace Typer. Replace its weak interactive-input story.

### argparse / stdlib

For broad adoption, provide examples for:

```python
argparse
cmd.Cmd
readline-compatible use
```

The stdlib audience cares about zero/low dependency, stable behavior, and fallback modes.

## 5. Rich / Textual / TUI world

### Textual

Textual is a Python framework for sophisticated terminal UIs and can run apps in terminal or browser contexts. ([GitHub][13])

Textual is not prompt_toolkit-compatible, but it is a major mental competitor. Your positioning could be:

```text
Textual: rich app framework
prompt_toolkit: interactive prompt/editing framework
your library: accessible prompt/editing/query framework
```

I would **not** try to be Textual v2. I would make sure your prompts can be used before launching Textual, after exiting Textual, or as a fallback when full-screen mode is inaccessible.

### Rich

Rich is mostly output/rendering, not input. But users will expect compatibility with Rich text, console markup, tables, panels, progress, tracebacks, etc.

A useful adapter:

```python
accessible_prompt.print = rich_console.print compatible
accessible_prompt.Style accepts rich-ish style strings
```

But accessibility warning: Rich output can become too visually semantic. Your library should have a “plain speech mode.”

## 6. Lower-level terminal competitors

These are not all direct compatibility targets, but they define the space:

```text
readline / pyreadline / gnureadline
curses
blessed
urwid
npyscreen
asciimatics
prompt_toolkit
Textual
cmd / cmd2
REPL libraries
questionary / InquirerPy / PyInquirer
Click / Typer / argparse
Rich
```

Compatibility priority:

1. `prompt_toolkit.prompt` and `PromptSession`
2. `Completer`, `Completion`, `Validator`, `History`, `KeyBindings`
3. Questionary-style prompts
4. InquirerPy / PyInquirer-style prompts
5. Click/Typer recipes
6. Optional full-screen `Application` subset
7. Textual/Rich coexistence, not replacement

## 7. The interfaces I’d design first

For adoption, I’d expose three APIs.

### A. A prompt_toolkit-ish low-level API

```python
from accessible_prompt import prompt, PromptSession
from accessible_prompt.completion import Completer, Completion
from accessible_prompt.validation import Validator, ValidationError
from accessible_prompt.history import FileHistory
from accessible_prompt.key_binding import KeyBindings
```

Goal: easy porting.

### B. A Questionary/Inquirer-style high-level API

```python
from accessible_prompt import ask

name = ask.text("Name?").run()
ok = ask.confirm("Continue?").run()
choice = ask.select("Pick one", choices=["a", "b"]).run()
items = ask.checkbox("Pick many", choices=["a", "b"]).run()
path = ask.path("File?").run()
```

Goal: new projects choose you directly.

### C. A schema API

This is the adoption trick:

```python
answers = ask.form([
    {"type": "text", "name": "project", "message": "Project name"},
    {"type": "confirm", "name": "private", "message": "Private repo?"},
    {"type": "select", "name": "license", "choices": ["MIT", "Apache-2.0", "AGPL-3.0"]},
])
```

Goal: migration from Inquirer-style tools and easy testing.

## 8. Where accessibility should intentionally diverge

A pure prompt_toolkit clone will inherit many accessibility problems. I’d make these first-class concepts:

```text
linear mode
screen-reader mode
low verbosity / high verbosity mode
no full-screen required
no animated redraw required
all choices enumerable
all choices searchable
stable focus model
explicit "where am I?" command
repeat prompt command
repeat choices command
describe current field command
plain text transcript mode
keyboard-only always
no mouse dependency
testable interaction transcript
```

The big design difference: **never require the user to understand a visual layout to proceed.**

For example, instead of a fuzzy select that visually updates a list under the cursor, support:

```text
License? Type to filter, number to choose, ? for choices, / to search.
1. MIT
2. Apache-2.0
3. AGPL-3.0
> 
```

That is boring in the best possible way.

## 9. Naming the compatibility promises

I’d document these explicitly:

```text
PTK-lite compatibility:
  prompt(), PromptSession, Completer, Validator, History, Style subset.

Questionary compatibility:
  text/confirm/select/checkbox/password/path/autocomplete forms.

Inquirer schema compatibility:
  list-of-dicts question definitions.

Click/Typer friendly:
  no global terminal takeover, clean stdout/stderr behavior, works inside commands.

Accessible-first runtime:
  linear prompts, transcripts, repeatable state, no visual-only UI requirement.
```

## My suggested adoption wedge

Don’t start with full-screen apps. Start with **accessible replacements for prompts inside normal CLIs**.

A realistic v1 target:

```text
input()
getpass()
click.prompt()
click.confirm()
typer.prompt-ish recipes
questionary.text/select/checkbox/confirm/password/path
InquirerPy basic prompt schemas
prompt_toolkit.prompt()
PromptSession.prompt()
Completer / Validator / History subset
```

That would cover the most common real-world use while avoiding the hardest terminal-rendering swamp. Then v2 can add a limited `Application`/layout adapter for people who already built prompt_toolkit apps.

[1]: https://python-prompt-toolkit.readthedocs.io/?utm_source=chatgpt.com "Python Prompt Toolkit 3.0 — prompt_toolkit 3.0.52 ..."
[2]: https://python-prompt-toolkit.readthedocs.io/en/stable/pages/advanced_topics/key_bindings.html?utm_source=chatgpt.com "More about key bindings — prompt_toolkit 3.0.52 documentation"
[3]: https://python-prompt-toolkit.readthedocs.io/en/stable/pages/reference.html?utm_source=chatgpt.com "Reference — prompt_toolkit 3.0.52 documentation"
[4]: https://github.com/ipython/ipython/issues/14255?utm_source=chatgpt.com "Incompatibility with prompt_toolkit 3.0.39 and 3.0.40 #14255"
[5]: https://github.com/prompt-toolkit/ptpython?utm_source=chatgpt.com "prompt-toolkit/ptpython: A better Python REPL"
[6]: https://xon.sh/prompt.html?utm_source=chatgpt.com "Prompt - xonsh 0.23.5 documentation"
[7]: https://github.com/prompt-toolkit?utm_source=chatgpt.com "prompt-toolkit"
[8]: https://lyz-code.github.io/blue-book/questionary/?utm_source=chatgpt.com "questionary - The Blue Book"
[9]: https://pypi.org/project/inquirerpy/?utm_source=chatgpt.com "inquirerpy"
[10]: https://stackoverflow.com/questions/71625485/pyinquirer-1-0-3-requires-prompt-toolkit-1-0-14-but-you-have-prompt-toolkit-3?utm_source=chatgpt.com "pyinquirer 1.0.3 requires prompt_toolkit==1.0.14, but you ..."
[11]: https://click.palletsprojects.com/?utm_source=chatgpt.com "— Click Documentation (8.4.x)"
[12]: https://typer.tiangolo.com/?utm_source=chatgpt.com "Typer"
[13]: https://github.com/textualize/textual/?utm_source=chatgpt.com "Textual"
