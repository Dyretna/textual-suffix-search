from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Markdown

from ..search import SuffixIndex
from ..utils import load_document, to_plain_text
from ..widgets import SearchBar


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
        markdown = load_document(book_path)
        self.markdown = markdown
        self.index = SuffixIndex(to_plain_text(markdown))

    def compose(self) -> ComposeResult:
        yield Footer()

        with Container(id="reader-container"):
            with VerticalScroll(id="reader-scroll"):
                self.reader = Markdown(self.markdown, id="reader")
                yield self.reader

            self.search_bar = SearchBar(self.index)
            yield self.search_bar

    def on_mount(self) -> None:
        self.scroll = self.query_one("#reader-scroll", VerticalScroll)
        self.scroll.focus()

    def action_search(self) -> None:
        """Toggle search bar."""
        self.search_bar.toggle()
