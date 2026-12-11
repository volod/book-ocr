"""Terminal answers for the interactive sessions: approval and identification."""

import getpass
from collections.abc import Sequence

import typer


def terminal_ask(question: str, choices: Sequence[str] = (), default: str = "") -> str:
    """Prompt until the answer is one of `choices` (any answer when there are none)."""
    shown = f"{question} [{'/'.join(choices)}]" if choices else question
    while True:
        answer = str(typer.prompt(shown, default=default, show_default=bool(default))).strip()
        if not choices or answer in choices:
            return answer
        typer.echo(f"Answer one of: {', '.join(choices)}")


def current_user() -> str:
    """The login name, the default reviewer of a record."""
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return "operator"
