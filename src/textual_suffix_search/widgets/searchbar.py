from typing import Optional

from textual.app import ComposeResult
from textual.containers import HorizontalGroup
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Input, Static

from .. import log
from ..search import SuffixIndex

logger = log.get(__name__)


class MatchSelected(Message):
    """Posted when the user navigates to a different match."""

    def __init__(self, position: int, length: int) -> None:
        super().__init__()
        self.position = position
        self.length = length


class MatchDisplay(Static):
    """Displays 'current of total' matches."""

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


class SearchBar(HorizontalGroup):
    """Search bar displayed at bottom of reader."""

    matches: list[Optional[int]] = []

    def __init__(self, index: SuffixIndex, **kwargs) -> None:
        super().__init__(**kwargs)
        self.index = index
        self.pattern = ""

    def on_input_changed(self, event: Input.Changed) -> None:
        """New search string typed."""
        self.pattern = event.value
        self.matches = self.index.search(self.pattern)
        match = self.query_one(MatchDisplay)
        match.total = len(self.matches)
        match.current = 1 if self.matches else 0
        if self.matches:
            self.post_message(MatchSelected(self.matches[0], len(self.pattern)))
        logger.debug("query=%r matches=%d", event.value, len(self.matches))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Event handler called when a button is pressed."""
        button_id = event.button.id
        match = self.query_one(MatchDisplay)

        if button_id == "back":
            match.current -= 1
            if match.current < 1:
                match.current = len(self.matches)

        elif button_id == "forward":
            match.current += 1
            if match.current > len(self.matches):
                match.current = 1

        self.post_message(
            MatchSelected(self.matches[match.current - 1], len(self.pattern))
        )

    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Enter any search string...",
            type="text",
            compact=True,
            select_on_focus=True,
            id="search-input",
        )
        yield MatchDisplay(id="match-display")
        with HorizontalGroup(id="search-buttons"):
            yield Button("<", id="back", variant="primary")
            yield Button(">", id="forward", variant="primary")

    def on_mount(self) -> None:
        self.display = False

    def toggle(self) -> None:
        self.display = not self.display

        if self.display:
            self.query_one(Input).focus()
