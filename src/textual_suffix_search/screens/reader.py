from bisect import bisect_right
from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Markdown

from .. import log
from ..blocks import build_blocks
from ..search import SuffixIndex
from ..utils import load_document, to_plain_text
from ..widgets import MatchSelected, SearchBar

logger = log.get(__name__)


class ReaderScreen(Screen):
    BINDINGS = [
        Binding("ctrl+f", "search", "search"),
        Binding("h", "switch_screen('home')", "home"),
    ]

    def __init__(self, book_path: Path, **kwargs) -> None:
        super().__init__(**kwargs)
        if not book_path.is_file():
            raise FileNotFoundError(f"File not found: {book_path}")

        markdown = load_document(book_path)
        self.blocks = build_blocks(markdown)
        self.block_starts = [block.start for block in self.blocks]

        self.markdown = markdown
        self.index = SuffixIndex(to_plain_text(markdown))

        self.block_widgets: list[Optional[Markdown]] = []

    def compose(self) -> ComposeResult:
        yield Footer()

        with Container(id="reader-container"):
            with VerticalScroll(id="reader-scroll"):
                for block in self.blocks:
                    widget = Markdown(block.markdown)
                    self.block_widgets.append(widget)
                    yield widget

            self.search_bar = SearchBar(self.index)
            yield self.search_bar

    def on_match_selected(self, event: MatchSelected) -> None:
        i = bisect_right(self.block_starts, event.position) - 1

        block = self.blocks[i]
        logger.debug(
            "match=%d block_start=%d preview=%r",
            event.position,
            block.start,
            block.markdown[:50],
        )

        self.block_widgets[i].scroll_visible(animate=False)

    def on_mount(self) -> None:
        self.scroll = self.query_one("#reader-scroll", VerticalScroll)
        self.scroll.focus()

    def action_search(self) -> None:
        """Toggle search bar."""
        self.search_bar.toggle()
