from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, HorizontalGroup, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Markdown

from ..utils import load_document


class SearchBar(HorizontalGroup):
    """Search bar displayed at bottom of reader."""

    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Enter any search string...",
            type="text",
            compact=True,
            select_on_focus=True,
            id="search-input",
        )
        with HorizontalGroup(id="search-buttons"):
            yield Button("<", id="back", variant="primary")
            yield Button(">", id="forward", variant="primary")

    def on_mount(self) -> None:
        self.display = False

    def toggle(self) -> None:
        self.display = not self.display

        if self.display:
            self.query_one(Input).focus()


class ReaderScreen(Screen):
    BINDINGS = [
        Binding("ctrl+f", "search", "search"),
        Binding("h", "switch_screen('home')", "home"),
    ]

    def __init__(self, book_path: Path, **kwargs) -> None:
        super().__init__(**kwargs)
        if not book_path.is_file():
            raise FileNotFoundError(f"File not found: {book_path}")
        self.book_path = book_path

    def compose(self) -> ComposeResult:
        yield Footer()

        with Container(id="reader-container"):
            with VerticalScroll(id="reader-scroll"):
                self.reader = Markdown(
                    load_document(self.book_path),
                    id="reader",
                )
                yield self.reader

            self.search_bar = SearchBar()
            yield self.search_bar

    def on_mount(self) -> None:
        self.scroll = self.query_one("#reader-scroll", VerticalScroll)
        self.scroll.focus()

    def action_search(self) -> None:
        """Toggle search bar."""
        self.search_bar.toggle()
