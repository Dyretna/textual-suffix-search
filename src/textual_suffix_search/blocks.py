import re
from dataclasses import dataclass

from .utils import to_plain_text


@dataclass
class TextBlock:
    markdown: str
    start: int
    plain_len: int


# Matches any run of 2 or more newlines: the paragraph separator in these
# markdown files. Using finditer (instead of split) keeps each separator's
# exact position and length, which is what makes offset accounting exact.
_SEPARATOR = re.compile(r"\n{2,}")


def build_blocks(markdown: str) -> list[TextBlock]:
    """
    Split a markdown document into blocks aligned with the global plain text.

    The invariant this guarantees: for every returned block,

        to_plain_text(markdown)[block.start:].startswith(to_plain_text(block.markdown))

    i.e. slicing the whole document's plain text at block.start lands exactly
    on the block's own plain text. Suffix search depends on this: a hit found
    in the full plain text must map back to the correct block (context window).
    """
    blocks: list[TextBlock] = []
    start = 0  # cursor in PLAIN-TEXT coordinates (what the search index sees)
    last = 0  # cursor in MARKDOWN coordinates (what we slice blocks from)

    # Two coordinate systems advance in lockstep. They are NOT the same:
    # to_plain_text() shrinks markdown (headings lose '#', links lose their
    # URL, emphasis markers vanish), but -- crucially -- it never touches
    # newline runs, so every separator passes through unchanged. That is the
    # property that lets us compute offsets analytically instead of searching
    # for each block's text in the full plain text (which would break on
    # duplicated paragraphs).
    for m in _SEPARATOR.finditer(markdown):
        # The text between the previous separator and this one is one block.
        chunk = markdown[last : m.start()]

        # Transform once, reuse twice: as the block's content-length
        # contribution and as the emptiness check.
        plain = to_plain_text(chunk)

        # Skip blocks whose plain text is empty (e.g. a paragraph that is
        # only an image link: "![](url)" strips to ""). They occupy zero
        # characters in plain-text coordinates, so they must not shift the
        # cursor -- but they DO get skipped as indexable blocks.
        if plain:
            blocks.append(TextBlock(markdown=chunk, start=start, plain_len=len(plain)))
            start += len(plain)

        # Charge the separator. We use the ACTUAL separator length, not a
        # hardcoded 2: files routinely contain runs of 3, 5 or 10+ newlines,
        # and undercounting here is what caused the original drifting bug.
        start += len(m.group())

        last = m.end()

    # The text after the final separator is the last block. Note: the tail
    # has no separator after it, so it contributes no separator length.
    if tail := markdown[last:]:
        tail_plain = to_plain_text(tail)

        blocks.append(
            TextBlock(
                markdown=tail,
                start=start,
                plain_len=len(tail_plain),
            )
        )

    return blocks
