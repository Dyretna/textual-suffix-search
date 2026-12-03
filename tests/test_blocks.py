"""Offset-stress tests for build_blocks / to_plain_text.

Every test is built around the same core invariant:

    full_plain = to_plain_text(markdown)
    for block in build_blocks(markdown):
        assert full_plain[block.start:].startswith(to_plain_text(block.markdown))

but pushes it through long documents, duplicate text, uneven blank-line
runs, and every markdown feature to_plain_text knows about — the cases
where accumulating offsets by hand tends to drift.
"""

import random
import statistics
from pathlib import Path

import pytest

from textual_suffix_search.blocks import TextBlock, build_blocks
from textual_suffix_search.utils import load_document, to_plain_text

BOOKS_DIR = Path(__file__).parent.parent / "books"

ALL_BOOKS = sorted(BOOKS_DIR.rglob("*.md"))


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def assert_offsets_align(markdown: str) -> list[TextBlock]:
    """Run the core invariant over every block and return the blocks."""
    full_plain = to_plain_text(markdown)
    blocks = build_blocks(markdown)

    for i, block in enumerate(blocks):
        plain_block = to_plain_text(block.markdown)
        assert plain_block, f"block {i} produced empty plain text"

        assert full_plain[block.start :].startswith(plain_block), (
            f"block {i} (start={block.start}) is misaligned:\n"
            f"  expected at: {full_plain[block.start : block.start + 40]!r}\n"
            f"  block plain: {plain_block[:40]!r}"
        )

    return blocks


def join(long_texts: list[str], separator: str = "\n\n") -> str:
    return separator.join(long_texts)


# A pool with deliberately repetitive content — duplicates are the classic
# way naive "find the block in the document" logic picks the wrong offset.
PARAGRAPHS = [
    "The claws moved through the ruins at dusk.",
    "He had seen the same soldier twice before.",
    "Second Variety designs weapons for the other varieties.",
    "Major Hendricks checked the radiation tabs again.",
    "David clutched the teddy bear and said nothing.",
    "lead-lined claws ignore the radiation tabs",
]

HEADINGS = ["# Forward Command", "## Section Two", "### Interlude", "# Notes"]
LIST_ITEMS = [
    "- first item with **emphasis**\n- second item with _stress_\n- third item",
    "+ a plus-list\n+ with two entries",
]
QUOTES = ["> quoted line one\n> quoted line two"]
LINK_LINES = [
    "See [the briefing](https://example.invalid/brief) for details.",
    "Bare text with no markup at all.",
]
IMAGE_LINES = [
    "![a diagram](https://example.invalid/img.png) followed by caption text."
]


def build_feature_pool(rng: random.Random) -> list[str]:
    """One representative markdown chunk of each kind to_plain_text handles."""
    pool: list[str] = []
    pool.extend(HEADINGS)
    pool.extend(PARAGRAPHS)
    pool.extend(LIST_ITEMS)
    pool.extend(QUOTES)
    pool.extend(LINK_LINES)
    pool.extend(IMAGE_LINES)
    rng.shuffle(pool)
    return pool


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------


class TestLongDocuments:
    def test_long_document_offsets_stay_aligned(self) -> None:
        """200 shuffled blocks in one document — offsets must not drift."""
        rng = random.Random(1234)
        pool = build_feature_pool(rng)

        chunks = [pool[rng.randrange(len(pool))] for _ in range(200)]
        doc = join(chunks)

        blocks = assert_offsets_align(doc)
        assert len(blocks) == 200

        # Offsets must be strictly increasing — a prerequisite for suffix search.
        starts = [b.start for b in blocks]
        assert starts == sorted(starts)
        assert len(set(starts)) == len(starts)

    def test_blocks_cover_the_whole_plain_text(self) -> None:
        """No gaps: each block's plain text ends where the next one begins."""
        rng = random.Random(99)
        chunks = build_feature_pool(rng)[:10] * 3
        doc = join(chunks)

        full_plain = to_plain_text(doc)
        blocks = assert_offsets_align(doc)

        pos = 0
        for block in blocks:
            plain_block = to_plain_text(block.markdown)
            assert block.start >= pos, "blocks overlap or went backwards"
            pos = block.start + len(plain_block)

        # Whatever to_plain_text does to separators, blocks must tile the text
        # up to at most leftover separator characters at the end.
        tail = full_plain[pos:]
        assert tail.strip() == ""

    def test_duplicate_paragraphs_keep_correct_offsets(self) -> None:
        """The same paragraph many times: each occurrence gets its own offset."""
        para = "Identical infiltration unit reports for duty."
        doc = join([para] * 30 + [para + " with a tail."])

        blocks = assert_offsets_align(doc)
        assert len(blocks) == 31

        # Consecutive occurrences sit exactly one (plain para + separator) apart.
        plain_len = len(to_plain_text(para))
        for prev, curr in zip(blocks, blocks[1:]):
            if (
                to_plain_text(prev.markdown)
                == to_plain_text(para)
                == to_plain_text(curr.markdown)
            ):
                assert curr.start - prev.start == plain_len + len("\n\n")


class TestSeparatorShapes:
    @pytest.mark.parametrize("sep", ["\n\n", "\n\n\n", "\n\n\n\n\n", "\n" * 10])
    def test_uneven_separator_runs(self, sep: str) -> None:
        doc = join(PARAGRAPHS, separator=sep)
        blocks = assert_offsets_align(doc)
        assert len(blocks) == len(PARAGRAPHS)

    def test_leading_and_trailing_blank_lines(self) -> None:
        doc = "\n\n\n" + join(PARAGRAPHS) + "\n\n\n"
        blocks = assert_offsets_align(doc)
        # The first real block must land after the leading blank lines, not on them.
        assert blocks[0].start > 0

    def test_mixed_separator_widths_throughout(self) -> None:
        seps = ["\n\n", "\n\n\n", "\n\n\n\n", "\n\n\n\n\n"]
        doc = PARAGRAPHS[0]
        for i, para in enumerate(PARAGRAPHS[1:]):
            doc += seps[i % len(seps)] + para
        assert_offsets_align(doc)


class TestFeatureInteractions:
    def test_all_features_interleaved_long(self) -> None:
        """Headings, lists, quotes, links, images and emphasis interleaved."""
        rng = random.Random(7)
        pool = build_feature_pool(rng)
        chunks = [pool[i % len(pool)] for i in range(60)]
        doc = join(chunks)
        blocks = assert_offsets_align(doc)

        # Sanity: the transformation actually changed some lengths, i.e. the
        # test really exercises length-changing markdown.
        assert any(len(to_plain_text(b.markdown)) != len(b.markdown) for b in blocks)

    def test_links_images_and_headings_change_length(self) -> None:
        chunks = [
            "# A heading with hashes",
            "A [link](https://example.invalid/very/long/url) mid-sentence.",
            "![alt text](https://example.invalid/another/long/url.png)",
            "**Bold**, _italic_, `code`, ~~strike~~.",
            "> A blockquote line",
            "- list item",
        ]
        assert_offsets_align(join(chunks))

    def test_empty_chunks_between_separators_are_skipped(self) -> None:
        """Runs of blank lines should yield one aligned block, not empty ones."""
        doc = "\n\n\nfirst\n\n\n\n\nsecond\n\nthird\n"
        blocks = assert_offsets_align(doc)
        plain_texts = [to_plain_text(b.markdown).strip() for b in blocks]
        assert all(plain_texts)
        assert plain_texts == ["first", "second", "third"]


class TestRoundtrip:
    def test_plain_text_reconstructs_from_chunks(self) -> None:
        """to_plain_text(whole) must equal what the chunks transform into.

        Guards against regex rules that match across a blank line (e.g. an
        unclosed link label spanning paragraphs): if chunk-wise and whole-wise
        transforms ever diverge, accumulated offsets silently drift.
        """
        rng = random.Random(31)
        chunks = build_feature_pool(rng)[:12]
        doc = join(chunks)
        assert_offsets_align(doc)  # invariant holds...

        # ...and additionally, the whole-document transform is consistent with
        # treating each chunk independently.
        whole = to_plain_text(doc)
        chunkwise = join([to_plain_text(c) for c in chunks])
        assert whole == chunkwise


class TestRealBooks:
    """Regression test: the offset invariant must hold for every book in books/."""

    @pytest.mark.parametrize("book", ALL_BOOKS, ids=lambda p: p.stem)
    def test_offsets_align_for_book(self, book: Path) -> None:
        doc = load_document(book)

        blocks = assert_offsets_align(doc)

        # Rough sanity: most blocks in prose carry a meaningful chunk of text.
        sizes = [len(to_plain_text(b.markdown)) for b in blocks]
        med = statistics.median(sizes)
        assert med < 2000, (
            f"{book.name}: median block {med:.0f} chars — missing separators?"
        )
        starts = [b.start for b in blocks]
        assert starts == sorted(starts)
