"""Reusable modal screens: destructive confirmation and full long-value viewer."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class ConfirmModal(ModalScreen[bool]):
    """Confirmation dialog for destructive or overwrite actions."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("n", "cancel", "No"),
        Binding("y", "confirm", "Yes"),
    ]

    DEFAULT_CSS = """
    ConfirmModal {
        align: center middle;
    }

    #confirm-dialog {
        width: 64;
        max-width: 90%;
        height: auto;
        border: round $warning;
        background: $surface;
        padding: 1 2;
    }

    #confirm-dialog:ansi {
        background: ansi_default;
    }

    #confirm-title {
        margin-bottom: 1;
    }

    #confirm-message {
        margin-bottom: 1;
    }

    #confirm-buttons {
        height: auto;
        align-horizontal: right;
    }

    #confirm-buttons Button {
        margin-left: 1;
    }
    """

    def __init__(self, title: str, message: str, confirm_label: str = "Confirm") -> None:
        super().__init__()
        self._title = title
        self._message = message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        """Render the modal confirmation card."""
        with Vertical(id="confirm-dialog"):
            yield Static(f"[bold yellow]{self._title}[/bold yellow]", id="confirm-title")
            yield Static(self._message, id="confirm-message")
            with Horizontal(id="confirm-buttons"):
                yield Button("Cancel", id="btn-confirm-no", variant="default")
                yield Button(self._confirm_label, id="btn-confirm-yes", variant="warning")

    def on_mount(self) -> None:
        """Focus Cancel by default to prevent accidental destructive confirmation."""
        self.query_one("#btn-confirm-no", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Dismiss modal with True on confirm or False on cancel."""
        self.dismiss(event.button.id == "btn-confirm-yes")

    def action_confirm(self) -> None:
        """Confirm via keyboard."""
        self.dismiss(True)

    def action_cancel(self) -> None:
        """Cancel via keyboard."""
        self.dismiss(False)


class LongValueModal(ModalScreen[None]):
    """Scrollable viewer showing a complete multi-line or long Event Detail field value."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("q", "close", "Close"),
        Binding("c", "copy_value", "Copy"),
        Binding("y", "copy_value", "Copy"),
    ]

    DEFAULT_CSS = """
    LongValueModal {
        align: center middle;
    }

    #long-value-dialog {
        width: 85%;
        height: 80%;
        border: round $primary;
        background: $surface;
        padding: 1 2;
    }

    #long-value-dialog:ansi {
        background: ansi_default;
    }

    #long-value-scroll {
        height: 1fr;
        border: round $secondary;
        padding: 1;
        margin: 1 0;
    }

    #long-value-buttons {
        height: auto;
        align-horizontal: right;
    }

    #long-value-buttons Button {
        margin-left: 1;
    }
    """

    def __init__(self, field_name: str, value: str) -> None:
        super().__init__()
        self._field_name = field_name
        self._value = value

    def compose(self) -> ComposeResult:
        """Render full field text inside a vertical scroll container."""
        with Vertical(id="long-value-dialog"):
            yield Static(f"[bold cyan]{self._field_name}[/bold cyan]", id="long-value-title")
            with VerticalScroll(id="long-value-scroll"):
                yield Static(self._value, markup=False, id="long-value-text")
            with Horizontal(id="long-value-buttons"):
                yield Button("Copy Row (C)", id="btn-long-copy", variant="primary")
                yield Button("Close (Esc)", id="btn-long-close", variant="default")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle Copy or Close button clicks."""
        if event.button.id == "btn-long-copy":
            self.action_copy_value()
        else:
            self.dismiss(None)

    def action_copy_value(self) -> None:
        """Copy the full field-value row via the workspace clipboard port."""
        res = self.app.workspace.copy_to_clipboard(f"{self._field_name}\t{self._value}")  # type: ignore[attr-defined]
        self.app.notify(res.message, severity="information" if res.ok else "warning")

    def action_close(self) -> None:
        """Dismiss the modal."""
        self.dismiss(None)
