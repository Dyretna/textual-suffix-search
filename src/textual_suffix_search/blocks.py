from dataclasses import dataclass

from .utils import to_plain_text


@dataclass
class TextBlock:
    markdown: str
    start: int


def build_blocks(markdown: str) -> list[TextBlock]:
    blocks = []

    start = 0

    for block in markdown.split("\n\n"):
        blocks.append(
            TextBlock(
                markdown=block,
                start=start,
            )
        )

        start += len(to_plain_text(block))

    return blocks
