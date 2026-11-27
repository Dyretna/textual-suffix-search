from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Static

from ..utils import csv2list
from .reader import ReaderScreen
from .strings import HOME_WELCOME


class HomeScreen(Screen):
    CSV_PATH = Path(Path.cwd()) / "books" / "collection.csv"

    def compose(self) -> "ComposeResult":
        with Vertical(id="home-container"):
            yield Static(HOME_WELCOME, id="welcome")
            with Vertical(id="table-container"):
                yield DataTable(id="book-table")

    def on_mount(self) -> None:
        table = self.query_one("#book-table", DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True
        rows = csv2list(self.CSV_PATH)

        print("len rows", len(rows), rows[:2])

        table.add_columns(*rows[0])
        table.add_rows(rows[1:])
        table.focus()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        title = self.query_one("#book-table", DataTable)
        row = title.get_row(event.row_key)
        path = Path(self.CSV_PATH.parent.parent / f"{row[3]}")
        self.app.push_screen(ReaderScreen(path))
