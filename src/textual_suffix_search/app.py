from textual.app import App
from textual.screen import Screen

from .screens import HomeScreen, ReaderScreen


class ReaderApp(App):
    CSS_PATH = "style.tcss"

    SCREENS = {"home": HomeScreen, "reader": ReaderScreen}

    MODES = {
        "Home": HomeScreen,
        "reader": ReaderScreen,
    }

    def get_default_screen(self) -> Screen:
        return HomeScreen()
