from textual.app import ComposeResult
from textual.containers import HorizontalGroup
from textual.reactive import reactive
from textual.widgets import Button, Input, Static


class FoundDisplay(Static):
    """Displays number of matches in the Search."""

    current = reactive(1)
    total = reactive(0)

    def watch_current(self) -> None:
        self._refresh()

    def watch_total(self) -> None:
        self._refresh()

    def _refresh(self) -> None:
        if self.total == 0:
            self.update("[i]no matches[/i]")
        else:
            self.update(f"[i]{self.current} of {self.total}[/i]")

    def update_current(self, n: int) -> None:
        """Called when search bar buttons are pressed."""
        if self.total == 0:
            return
        # wrap around
        self.current = ((n - 1) % self.total) + 1

    def update_on_input_changed(self) -> None:
        """Called when there are input changes. Resets to hit 1."""
        # placeholder: count actual matches here later
        self.total = 0  # <- replace
        self.current = 1 if self.total else 0


class SearchBar(HorizontalGroup):
    """Search bar displayed at bottom of reader."""

    def on_input_changed(self, event: Input.Changed) -> None:
        """New search string typed."""
        found = self.query_one(FoundDisplay)
        found.update_on_input_changed()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Event handler called when a button is pressed."""
        button_id = event.button.id
        found = self.query_one(FoundDisplay)
        if button_id == "back":
            found.update_current(found.current - 1)
        elif button_id == "forward":
            found.update_current(found.current + 1)

    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Enter any search string...",
            type="text",
            compact=True,
            select_on_focus=True,
            id="search-input",
        )
        yield FoundDisplay(id="found-display")
        with HorizontalGroup(id="search-buttons"):
            yield Button("<", id="back", variant="primary")
            yield Button(">", id="forward", variant="primary")

    def on_mount(self) -> None:
        self.display = False

    def toggle(self) -> None:
        self.display = not self.display

        if self.display:
            self.query_one(Input).focus()
