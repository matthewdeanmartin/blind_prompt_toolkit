"""Light-touch I/O seams for alternate front ends."""

from __future__ import annotations

import getpass
import io
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from contextvars import ContextVar
from typing import Any, Protocol

WINDOWS_INLINE_EOF_CHAR = "\x1a"


class PromptCallback(Protocol):
    """Callable protocol for injected prompt handlers."""

    def __call__(self, prompt: str, *, secret: bool = False) -> str: ...


prompt_handler_var: ContextVar[PromptCallback | None] = ContextVar("prompt_handler_var", default=None)


class InputBackend(Protocol):
    """Minimal terminal-input backend interface."""

    supports_multiline: bool
    supports_completion: bool
    supports_history: bool

    def read_line(self, prompt: str) -> str: ...

    def configure(self, cfg: Any) -> None: ...

    def shutdown(self) -> None: ...


class ReadlineBackend:
    """stdlib input() backend with optional readline history."""

    supports_multiline = False
    supports_completion = False
    supports_history = False

    def __init__(self) -> None:
        self.readline_mod: Any = None
        self.configured = False

    def configure(self, cfg: Any = None) -> None:
        if self.configured:
            return
        self.configured = True
        try:
            import readline as rl_mod  # type: ignore[import]
            self.readline_mod = rl_mod
            self.supports_history = True
        except ImportError:
            try:
                import pyreadline3 as prl_mod  # type: ignore[import]
                self.readline_mod = prl_mod
                self.supports_history = True
            except ImportError:
                pass

    def read_line(self, prompt: str) -> str:
        return input(prompt)

    def shutdown(self) -> None:
        pass


class PromptToolkitBackend:
    """prompt-toolkit backend with multiline editing."""

    supports_multiline = True
    supports_completion = True
    supports_history = True

    def __init__(self) -> None:
        import prompt_toolkit  # noqa: F401
        from prompt_toolkit import PromptSession
        from prompt_toolkit.history import InMemoryHistory

        self.PromptSession = PromptSession
        self.InMemoryHistory = InMemoryHistory
        self.session: Any = None
        self.multiline_session: Any = None

    def configure(self, cfg: Any = None) -> None:
        from prompt_toolkit.filters import is_done
        from prompt_toolkit.key_binding import KeyBindings

        history = self.InMemoryHistory()
        self.session = self.PromptSession(history=history)

        submit_kb = KeyBindings()

        @submit_kb.add("escape", "s")
        def submit_alt_s(event):  # type: ignore[misc]
            event.current_buffer.validate_and_handle()

        @submit_kb.add("c-o")
        def insert_newline(event):  # type: ignore[misc]
            event.current_buffer.insert_text("\n")

        # pylint: disable=invalid-unary-operand-type
        @submit_kb.add("c-z", filter=~is_done)
        def ctrl_z_submit(event):  # type: ignore[misc]
            buf = event.current_buffer
            if buf.text:
                buf.validate_and_handle()
            else:
                raise EOFError

        self.multiline_session = self.PromptSession(
            history=history,
            multiline=True,
            key_bindings=submit_kb,
        )

    def read_line(self, prompt: str) -> str:
        if self.session is None:
            return input(prompt)
        return self.session.prompt(prompt)

    def read_multiline(self, prompt: str) -> str:
        if self.multiline_session is None:
            return input(prompt)
        return self.multiline_session.prompt(prompt)

    def shutdown(self) -> None:
        pass


active_backend: InputBackend | None = None


def make_backend() -> InputBackend:
    try:
        return PromptToolkitBackend()
    except (ImportError, ModuleNotFoundError):
        return ReadlineBackend()


def get_backend() -> InputBackend:
    """Return the active backend, creating it on first call."""
    global active_backend  # noqa: PLW0603
    if active_backend is None:
        active_backend = make_backend()
    return active_backend


def configure_interactive_io(cfg: Any = None) -> None:
    """Initialise the active backend. Call once at startup."""
    global active_backend  # noqa: PLW0603
    backend = get_backend()
    try:
        backend.configure(cfg)
    except Exception:
        if not isinstance(backend, ReadlineBackend):
            active_backend = ReadlineBackend()
            active_backend.configure(cfg)


def shutdown_interactive_io() -> None:
    """Flush and tear down the active backend. Call once at shutdown."""
    if active_backend is not None:
        active_backend.shutdown()


def read_prompt(prompt: str, *, secret: bool = False) -> str:
    """Read interactive input from the active prompt handler or the console."""
    handler = prompt_handler_var.get()
    if handler is not None:
        return handler(prompt, secret=secret)
    if secret:
        return getpass.getpass(prompt)
    return get_backend().read_line(prompt)


@contextmanager
def prompt_handler(prompt_callback: PromptCallback | None):
    """Install a prompt callback for the current execution context."""
    token = prompt_handler_var.set(prompt_callback)
    try:
        yield
    finally:
        prompt_handler_var.reset(token)


@contextmanager
def redirect_standard_io(
    *,
    stdout: Any = None,
    stderr: Any = None,
):
    """Redirect stdout/stderr for the duration of a context."""
    with ExitStack() as stack:
        if stdout is not None:
            stack.enter_context(redirect_stdout(stdout))
        if stderr is not None:
            stack.enter_context(redirect_stderr(stderr))
        yield


class NullTextIO(io.TextIOBase):
    """Writable text sink that ignores all content."""

    def write(self, text: str) -> int:
        return len(text)

    def writable(self) -> bool:
        return True
