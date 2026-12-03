from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer

from .. import log
from ..blocks import build_blocks
from ..search import SuffixIndex
from ..utils import load_document, to_plain_text
from ..widgets import MarkdownBlockView, MatchSelected, SearchBar

logger = log.get(__name__)


@dataclass
class Highlight:
    block_idx: int
    start: int
    length: int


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

        self.block_widgets: list[MarkdownBlockView] = []

        self._lit: Optional[Highlight] = None

    def compose(self) -> ComposeResult:
        yield Footer()

        with Container(id="reader-container"):
            with VerticalScroll(id="reader-scroll"):
                for block in self.blocks:
                    widget = MarkdownBlockView(block)
                    self.block_widgets.append(widget)
                    yield widget

            self.search_bar = SearchBar(self.index)
            yield self.search_bar

    def on_match_selected(self, event: MatchSelected) -> None:
        """Scroll to and highlight the selected match."""

        idx = bisect_right(self.block_starts, event.position) - 1

        block = self.blocks[idx]
        local = event.position - block.start
        query_len = event.length

        logger.debug(
            "match_selected: pos=%d -> block=%d (block_start=%d, local=%d)",
            event.position,
            idx,
            block.start,
            local,
        )

        if local < 0 or local + query_len > block.plain_len:
            logger.warning(
                "span out of bounds: local=%d length=%d plain_len=%d",
                local,
                query_len,
                block.plain_len,
            )
            return

        if self._lit is not None:
            self.block_widgets[self._lit.block_idx].clear_highlight()

            logger.debug(
                "cleared previous highlight in block=%d",
                self._lit.block_idx,
            )

        self.block_widgets[idx].highlight(local, query_len, event.text)

        self._lit = Highlight(
            block_idx=idx,
            start=local,
            length=query_len,
        )

        logger.debug(
            "highlighted block=%d span=[%d:%d]",
            idx,
            local,
            local + query_len,
        )

        self.block_widgets[idx].scroll_visible(animate=False)

        logger.debug("scrolled to block=%d", idx)

    def on_mount(self) -> None:
        self.scroll = self.query_one("#reader-scroll", VerticalScroll)
        self.scroll.focus()

    def action_search(self) -> None:
        """Toggle search bar."""
        self.search_bar.toggle()
