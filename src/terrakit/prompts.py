"""Arrow-key interactive prompts inspired by modern CLI coding agents.

Supports Up/Down/j/k navigation, number hotkeys, and Enter to confirm on interactive
TTYs (Windows via msvcrt, POSIX via termios), while degrading cleanly to line input
for non-interactive streams and automated CLI tests. Never prints noisy inline
sample defaults like "(azure)" or "[a/b]".
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass

from rich.console import Console
from rich.live import Live
from rich.text import Text

from terrakit.ui import FinOpsPalette, ThemeMode, get_palette, glyphs_for


@dataclass(frozen=True)
class SelectOption:
    """Single selectable choice presented in an arrow-key prompt."""

    value: str
    label: str
    hint: str = ""


if sys.platform == "win32":
    import msvcrt

    def _read_single_key() -> str:
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            ext = msvcrt.getwch()
            if ext == "H":
                return "UP"
            if ext == "P":
                return "DOWN"
            return ""
        if ch == "\r":
            return "ENTER"
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch == "\x1b":
            return "ESC"
        return ch
else:
    import termios
    import tty

    def _read_single_key() -> str:
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                nxt = sys.stdin.read(1)
                if nxt == "[":
                    direction = sys.stdin.read(1)
                    if direction == "A":
                        return "UP"
                    if direction == "B":
                        return "DOWN"
                return "ESC"
            if ch in ("\r", "\n"):
                return "ENTER"
            if ch == "\x03":
                raise KeyboardInterrupt
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def _is_interactive_tty() -> bool:
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except OSError:
        return False


def _render_selector_view(
    *,
    prompt_title: str,
    options: Sequence[SelectOption],
    selected_idx: int,
    palette: FinOpsPalette,
    console: Console,
    step_label: str | None = None,
) -> Text:
    g = glyphs_for(console)
    view = Text()
    if step_label:
        view.append(f"  {step_label}  ", style=palette.text_muted)
    else:
        view.append("  ")
    view.append(f"{prompt_title}\n", style=f"bold {palette.text_primary}")

    for idx, opt in enumerate(options):
        is_active = idx == selected_idx
        if is_active:
            view.append(f"  {g.pointer} ", style=f"bold {palette.primary}")
            view.append(opt.label, style=f"bold {palette.text_primary}")
            if opt.hint:
                view.append(f"  {opt.hint}", style=palette.text_secondary)
        else:
            view.append("    ")
            view.append(opt.label, style=palette.text_muted)
            if opt.hint:
                view.append(f"  {opt.hint}", style=palette.border_strong)
        view.append("\n")

    view.append(
        "    use arrow keys to move, enter to select",
        style=palette.text_muted,
    )
    return view


def _print_selected_summary(
    console: Console,
    *,
    prompt_title: str,
    chosen: SelectOption,
    palette: FinOpsPalette,
) -> None:
    g = glyphs_for(console)
    summary = Text()
    summary.append(f"  {g.check} ", style=palette.emerald)
    summary.append(f"{prompt_title}", style=palette.text_muted)
    summary.append("  ")
    summary.append(chosen.label, style=f"bold {palette.text_primary}")
    if chosen.hint:
        summary.append(f"  {g.bullet}  {chosen.hint}", style=palette.text_muted)
    console.print(summary)


def select_option(
    console: Console,
    prompt_title: str,
    options: Sequence[SelectOption],
    *,
    theme_mode: ThemeMode = ThemeMode.DARK,
    step_label: str | None = None,
) -> str:
    """Present a coding-agent style interactive option selector and return option.value."""
    if not options:
        raise ValueError("select_option requires at least one option.")

    palette = get_palette(theme_mode)
    g = glyphs_for(console)

    if _is_interactive_tty():
        selected_idx = 0
        with Live(
            _render_selector_view(
                prompt_title=prompt_title,
                options=options,
                selected_idx=selected_idx,
                palette=palette,
                console=console,
                step_label=step_label,
            ),
            console=console,
            transient=True,
            auto_refresh=False,
        ) as live:
            while True:
                key = _read_single_key()
                if key in ("UP", "k", "K"):
                    selected_idx = (selected_idx - 1) % len(options)
                elif key in ("DOWN", "j", "J"):
                    selected_idx = (selected_idx + 1) % len(options)
                elif key == "ENTER":
                    chosen = options[selected_idx]
                    break
                elif key == "ESC":
                    raise KeyboardInterrupt
                elif key.isdigit():
                    num = int(key)
                    if 1 <= num <= len(options):
                        chosen = options[num - 1]
                        break
                live.update(
                    _render_selector_view(
                        prompt_title=prompt_title,
                        options=options,
                        selected_idx=selected_idx,
                        palette=palette,
                        console=console,
                        step_label=step_label,
                    ),
                    refresh=True,
                )

        _print_selected_summary(
            console,
            prompt_title=prompt_title,
            chosen=chosen,
            palette=palette,
        )
        return chosen.value

    # Non-TTY fallback (pipes, automated tests): clean numbered list, no sample defaults.
    header = Text()
    if step_label:
        header.append(f"  {step_label}  ", style=palette.text_muted)
    else:
        header.append("  ")
    header.append(prompt_title, style=f"bold {palette.text_primary}")
    console.print(header)

    for idx, opt in enumerate(options, start=1):
        line = Text()
        line.append(f"    {idx}. ", style=palette.primary)
        line.append(opt.label, style=palette.text_primary)
        if opt.hint:
            line.append(f"  {opt.hint}", style=palette.text_muted)
        console.print(line)

    by_value = {opt.value.lower(): opt for opt in options}
    by_label = {opt.label.lower(): opt for opt in options}

    while True:
        console.print(Text(f"  {g.pointer} ", style=palette.primary), end="")
        raw = sys.stdin.readline()
        if raw == "":
            raise EOFError("Unexpected end of input while awaiting selection.")
        token = raw.strip()
        if token.isdigit():
            idx = int(token)
            if 1 <= idx <= len(options):
                chosen = options[idx - 1]
                _print_selected_summary(
                    console,
                    prompt_title=prompt_title,
                    chosen=chosen,
                    palette=palette,
                )
                return chosen.value
        lowered = token.lower()
        if lowered in by_value:
            chosen = by_value[lowered]
            _print_selected_summary(
                console,
                prompt_title=prompt_title,
                chosen=chosen,
                palette=palette,
            )
            return chosen.value
        if lowered in by_label:
            chosen = by_label[lowered]
            _print_selected_summary(
                console,
                prompt_title=prompt_title,
                chosen=chosen,
                palette=palette,
            )
            return chosen.value
        console.print(
            Text(
                f"    Please choose 1-{len(options)} or enter an option name.",
                style=palette.crimson,
            )
        )


def prompt_text_clean(
    console: Console,
    prompt_title: str,
    *,
    theme_mode: ThemeMode = ThemeMode.DARK,
    step_label: str | None = None,
    suffix: str = "",
) -> str:
    """Prompt for free-form input with zero parenthesized sample defaults."""
    palette = get_palette(theme_mode)
    g = glyphs_for(console)

    header = Text()
    if step_label:
        header.append(f"  {step_label}  ", style=palette.text_muted)
    else:
        header.append("  ")
    header.append(prompt_title, style=f"bold {palette.text_primary}")
    if suffix:
        header.append(f" {suffix}", style=palette.text_muted)
    console.print(header)

    while True:
        console.print(Text(f"  {g.pointer} ", style=palette.primary), end="")
        raw = sys.stdin.readline()
        if raw == "":
            raise EOFError("Unexpected end of input.")
        cleaned = raw.strip()
        if cleaned:
            return cleaned
        console.print(Text("    Value cannot be empty.", style=palette.crimson))
