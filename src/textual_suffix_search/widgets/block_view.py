from rich.text import Text
from textual.widgets import Static

from ..blocks import TextBlock
from ..utils import to_plain_text


class BlockView(Static):
    def __init__(self, block: TextBlock) -> None:
        self.block = block
        self._text = Text(to_plain_text(block.markdown))
        super().__init__(self._text)

    def highlight(self, start: int, length: int) -> None:
        """span in block-local plain coordinates"""
        self._text.stylize("bold on magenta", start, start + length)
        self.update(self._text)

    def clear_highlight(self) -> None:
        self._text = Text(to_plain_text(self.block.markdown))
        self.update(self._text)
