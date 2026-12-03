from textual.app import ComposeResult
from textual.containers import HorizontalGroup
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Input, Static

from .. import log
from ..search import SuffixIndex

logger = log.get(__name__)


class MatchSelected(Message):
    """Posted when the user navigates to a different match.

    Carries the matched text as well as the position so the receiver can
    anchor on the actual hit string instead of trusting the offset alone
    (positions drift when the rendered markdown differs from the source).
    """

    def __init__(self, position: int, length: int, text: str = "") -> None:
        super().__init__()
        self.position = position
        self.length = length
        self.text = text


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

    def __init__(self, index: SuffixIndex, **kwargs) -> None:
        super().__init__(**kwargs)
        self.index = index
        self.pattern = ""
        # Instance attribute, not a class attribute: a class-level mutable
        # list would be shared between every SearchBar ever created (e.g.
        # two ReaderScreens), so one screen's stale matches could leak into
        # the other's navigation.
        self.matches: list[int] = []

    def on_input_changed(self, event: Input.Changed) -> None:
        """New search string typed."""
        self.pattern = event.value
        match = self.query_one(MatchDisplay)

        # Empty query: reset state instead of searching for "" (which a
        # suffix index would happily report as a match at every position).
        if not self.pattern:
            self.matches = []
            match.total = 0
            match.current = 0
            logger.debug("query cleared")
            return

        raw = self.index.search(self.pattern)
        # Defensive: drop None entries so navigation can never index into
        # one. If SuffixIndex.search really can return None, fix the type
        # there too -- but don't let this widget crash because of it.
        self.matches = [m for m in raw if m is not None]

        match.total = len(self.matches)
        match.current = 1 if self.matches else 0

        if self.matches:
            self.post_message(self._message_for(0))

        logger.debug("query=%r matches=%d", event.value, len(self.matches))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Event handler called when a button is pressed."""
        button_id = event.button.id
        match = self.query_one(MatchDisplay)

        # Without matches there is nothing to navigate to; indexing
        # self.matches[match.current - 1] with an empty list would raise
        # IndexError (and match.current - 1 could even be -1).
        if not self.matches:
            logger.debug("button %s pressed with no matches; ignored", button_id)
            return

        if button_id == "back":
            match.current -= 1
            if match.current < 1:
                match.current = len(self.matches)

        elif button_id == "forward":
            match.current += 1
            if match.current > len(self.matches):
                match.current = 1

        else:
            return

        self.post_message(self._message_for(match.current - 1))

    def _message_for(self, match_index: int) -> MatchSelected:
        """Build a MatchSelected for the match at the given index."""
        return MatchSelected(
            self.matches[match_index],
            len(self.pattern),
            self.pattern,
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
