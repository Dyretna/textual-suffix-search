from pathlib import Path

from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import MarkdownViewer

from ..utils import load_document


class ReaderScreen(Screen):
    def __init__(self, book_path: Path | str, **kwargs) -> None:
        super().__init__(**kwargs)
        if not book_path.is_file():
            raise FileExistsError(f"File not found {book_path}")
        self.book_path = book_path

    def compose(self) -> ComposeResult:
        markdown = load_document(self.book_path)
        yield MarkdownViewer(markdown=markdown, show_table_of_contents=True)
