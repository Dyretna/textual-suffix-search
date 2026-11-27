from pathlib import Path

from textual.app import App
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Header

from src.screens import HomeScreen, ReaderScreen


class ReaderApp(App):
    CSS_PATH = [Path(Path.cwd()) / "src" / "screens" / "home.tcss"]

    SCREENS = {"home": HomeScreen, "reader": ReaderScreen}

    BINDINGS = [
        Binding("h", "switch_screen('home')", "Home"),
    ]

    MODES = {
        "Home": HomeScreen,
        "reader": ReaderScreen,
    }

    def get_default_screen(self) -> Screen:
        return HomeScreen()

    def compose(self):
        yield Header(show_clock=True)
        yield Footer()


if __name__ == "__main__":
    app = ReaderApp()
    app.run()
    import sys

    sys.exit(app.return_code or 0)
