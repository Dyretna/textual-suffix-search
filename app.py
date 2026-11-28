from pathlib import Path

from textual.app import App
from textual.screen import Screen

from src.screens import HomeScreen, ReaderScreen


class ReaderApp(App):
    CSS_PATH = [
        Path(Path.cwd()) / "src" / "screens" / "home.tcss",
        Path(Path.cwd()) / "src" / "screens" / "reader.tcss",
    ]

    SCREENS = {"home": HomeScreen, "reader": ReaderScreen}

    MODES = {
        "Home": HomeScreen,
        "reader": ReaderScreen,
    }

    def get_default_screen(self) -> Screen:
        return HomeScreen()


if __name__ == "__main__":
    app = ReaderApp()
    app.run()
    import sys

    sys.exit(app.return_code or 0)
