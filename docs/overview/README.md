# Overview

`blind_prompt_toolkit` is a blind-first, accessibility-focused terminal UI library designed
as a drop-in replacement for [python-prompt-toolkit](https://python-prompt-toolkit.readthedocs.io/).

## Design Philosophy

- **Linear navigation** — all interactions follow a predictable top-to-bottom flow, compatible with
  screen readers and braille displays.
- **No visual-only affordances** — no spinners, progress bars, or decorations that convey meaning
  only through colour or position.
- **Keyboard-first** — every interaction is completable without a mouse.
- **Typed throughout** — strict mypy compliance; the full public API is annotated.
