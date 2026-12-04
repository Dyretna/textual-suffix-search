from dataclasses import dataclass
from typing import Optional

from textual.content import Content
from textual.widget import Widget
from textual.widgets import Markdown

from .. import log
from ..blocks import TextBlock

logger = log.get(__name__)

HIGHLIGHT_STYLE = "bold on magenta"

# Markdown parses its source asynchronously: children do not exist yet at
# on_mount. Retry on a timer until they appear (~2.5 s headroom).
_CAPTURE_MAX_RETRIES = 50
_CAPTURE_RETRY_DELAY = 0.05


@dataclass
class Segment:
    """One rendered text segment owned by a Markdown child widget."""

    widget: Widget
    pristine: Content
    start: int
    end: int


class MarkdownBlockView(Markdown):
    """Renders one text block as markdown and can highlight search hits.

    Highlight spans are given in BLOCK-LOCAL plain-text coordinates, i.e.
    offsets into ``to_plain_text(block.markdown)`` -- the same coordinate
    system as the suffix index and ``build_blocks``. Rendering removes
    markdown syntax, so offsets drift; we absorb that by locating the
    actual match text in the rendered text near the requested offset.
    """

    def __init__(self, block: TextBlock) -> None:
        super().__init__(block.markdown)
        self.block = block

        # Collected once Markdown has finished parsing (see _capture):
        self._segments: list[Segment] = []
        self._plain: str = ""

        self._ready = False  # _capture has succeeded
        self._lit = False  # a highlight is currently active
        self._retries = 0

    # ------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------

    def on_mount(self) -> None:
        # Tolerate both Textual variants: some versions define
        # Markdown.on_mount, others do not (calling it unguarded raises).
        parent_mount = getattr(super(), "on_mount", None)
        if callable(parent_mount):
            parent_mount()
        self.call_after_refresh(self._capture)

    def _capture(self) -> None:
        """Collect children's Content once Markdown's parsing is done."""

        if self._ready:
            return

        segments: list[Segment] = []
        parts: list[str] = []
        offset = 0

        for child, content in self._iter_child_contents():
            start = offset
            end = start + len(content.plain)

            segments.append(Segment(child, content, start, end))
            parts.append(content.plain)
            offset = end

        if not segments:
            if self._retries < _CAPTURE_MAX_RETRIES:
                self._retries += 1
                self.set_timer(_CAPTURE_RETRY_DELAY, self._capture)
            else:
                logger.warning(
                    "capture gave up on block at %d",
                    self.block.start,
                )
            return

        self._segments = segments
        self._plain = "".join(parts)

        self._ready = True

        logger.debug(
            "captured block@%d: %d children, %d chars",
            self.block.start,
            len(segments),
            len(self._plain),
        )

    def _iter_child_contents(self):
        """(widget, Content) for each rendered child that holds text.

        The ONLY place that touches Textual's private _content attribute.
        Content may be absent (non-text children) or empty (children that
        render only decorations); both are skipped, and empty ones are
        offset-safe to skip since they contribute no characters.
        """
        for child in self.walk_children():
            content = getattr(child, "_content", None)
            if isinstance(content, Content) and content.plain:
                yield child, content

    # ------------------------------------------------------------
    # highlight
    # ------------------------------------------------------------

    def highlight(self, start: int, length: int, text: str) -> None:
        """Highlight the span [start, start+length) in block-local plain
        coordinates. ``text`` is the actual matched string; it is located
        in the rendered text near the mapped offset, which absorbs the
        drift caused by stripped markdown syntax.
        """
        self.clear_highlight()

        if not self._ready:
            self._capture()  # lazy capture if a search beat the timer
        if not self._ready:
            logger.warning(
                "highlight before capture (block@%d); ignoring",
                self.block.start,
            )
            return

        if not text:
            raise ValueError(
                "highlight() requires the matched text "
                "(use it to anchor the offset in rendered coordinates)"
            )

        pos = self._find_near(self._plain, text, start)
        if pos is None:
            logger.warning(
                "match text %r not found in rendered block@%d",
                text,
                self.block.start,
            )
            return

        end = pos + len(text)

        # Style every child that owns part of [pos, end).
        for segment in self._segments:
            local_start = max(pos, segment.start)
            local_end = min(end, segment.end)

            if local_start >= local_end:
                continue

            styled = segment.pristine.stylize(
                HIGHLIGHT_STYLE,
                local_start - segment.start,
                local_end - segment.start,
            )

            if styled is not None:
                segment.widget.update(styled)

        self._lit = True
        self._segments[self._owner_at(pos)].widget.scroll_visible(animate=False)

    def clear_highlight(self) -> None:
        """Restore every child's unstyled content via the same channel.

        Unconditional and idempotent: Static.update() does not rebind
        ``_content`` in this Textual version, so an ``is not pristine``
        identity check would silently skip the restore.
        """
        if not self._lit or not self._ready:
            return
        for segment in self._segments:
            segment.widget.update(segment.pristine)
        self._lit = False

    # ---------------------------------------------------------------
    # helpers
    # ---------------------------------------------------------------

    def _owner_at(self, offset: int) -> int:
        """Index of the child owning the given offset in _plain."""
        for index, segment in enumerate(self._segments):
            if offset < segment.end:
                return index
        return len(self._bounds) - 1

    @staticmethod
    def _find_near(haystack: str, needle: str, approx: int) -> Optional[int]:
        """Occurrence of needle closest to approx, searched in growing
        windows (64, 256, 1024, then everywhere). Returns None when the
        needle does not occur at all."""
        if not needle:
            return None
        for window in (64, 256, 1024, None):
            if window is None:
                lo, hi = 0, len(haystack)
            else:
                lo = max(0, approx - window)
                hi = min(len(haystack), approx + len(needle) + window)
            best = None
            pos = haystack.find(needle, lo)
            while pos != -1 and pos < hi:
                if best is None or abs(pos - approx) < abs(best - approx):
                    best = pos
                pos = haystack.find(needle, pos + 1)
            if best is not None:
                return best
        return None
