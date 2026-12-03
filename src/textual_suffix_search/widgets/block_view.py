from difflib import SequenceMatcher
from typing import Optional

from textual.content import Content
from textual.widgets import Markdown

from .. import log
from ..blocks import TextBlock
from ..utils import to_plain_text

logger = log.get(__name__)

HIGHLIGHT_STYLE = "bold on magenta"

# How often _capture retries when Markdown's async parsing has not produced
# any renderable children yet. At ~50 ms per attempt this covers ~2.5 s,
# far beyond any realistic parse time for a book-sized block.
_CAPTURE_MAX_RETRIES = 50
_CAPTURE_RETRY_DELAY = 0.05


class MarkdownBlockView(Markdown):
    """A Markdown widget that can highlight a span given in BLOCK-LOCAL
    plain-text coordinates (i.e. offsets into ``to_plain_text(block.markdown)``,
    the same coordinate system the suffix index and ``build_blocks`` use).

    Lifecycle, and why every stage exists:

    1. ``Markdown`` builds its children (and their ``Content`` objects)
       asynchronously -- they do not exist yet in ``__init__`` and may not
       exist at ``on_mount``. Therefore ``_capture`` retries on a timer until
       children appear, and ``highlight`` lazily triggers one last capture
       attempt if a search arrives early.
    2. After capture, an alignment between the block's SOURCE plain text and
       the RENDERED text is built once with difflib. Emphasis markers, link
       URLs and heading markers vanish during rendering, so source offsets
       drift; the alignment maps them back.
    3. ``highlight`` anchors on the actual match text near the mapped offset
       (absorbing residual drift), splits the span across the children that
       own the characters, and styles each child's Content.
    4. Restyling AND restoration go through the PUBLIC ``Static.update()``
       API, which feeds the whole repaint pipeline (cache invalidation
       included). Never gate restoration on ``owner._content`` identity:
       in this Textual version update() does not rebind that attribute, so
       such a check would silently skip every clear.
    """

    def __init__(self, block: TextBlock) -> None:
        super().__init__(block.markdown)
        self.block = block
        # Filled in by _capture() after mount:
        self._owners: list = []  # widgets holding a Content, document order
        self._bounds: list[tuple[int, int]] = []  # rendered [start, end) per owner
        self._anchors: list[tuple[int, int, bool]] = []  # (src, rnd, exact_region)
        self._rendered_plain: str = ""
        self._pristine: list[Content] = []
        self._mapped: bool = False
        self._lit: bool = False
        self._capture_retries: int = 0

    # ------------------------------------------------------------------ mount

    def on_mount(self) -> None:
        # Version-tolerant: some Textual versions define Markdown.on_mount,
        # others dispatch mount work differently and have no such method at
        # all -- calling super().on_mount() then raises AttributeError.
        parent_mount = getattr(super(), "on_mount", None)
        if callable(parent_mount):
            parent_mount()
        self._capture_retries = 0
        self.call_after_refresh(self._capture)

    def _capture(self) -> None:
        """Collect children's Content and build the source->rendered alignment.

        Called once via call_after_refresh after mount, then retried on a
        timer until Markdown's asynchronous parsing has produced children.
        """
        if self._mapped:
            return

        owners: list = []
        bounds: list[tuple[int, int]] = []
        rendered_parts: list[str] = []
        offset = 0

        for child in self.walk_children():
            content = getattr(child, "_content", None)
            # Content may be missing (non-text children) or empty (children
            # that render only decorations). Both are skipped, but empty
            # ones contribute no characters so skipping is offset-safe.
            if not isinstance(content, Content) or not content.plain:
                continue
            owners.append(child)
            bounds.append((offset, offset + len(content.plain)))
            rendered_parts.append(content.plain)
            offset += len(content.plain)

        if not owners:
            # Markdown has not finished parsing yet -- try again shortly
            # instead of giving up (this was the bug behind "searching works
            # but no highlight is visible").
            logger.debug(
                "capture: no children yet for block@%d (attempt %d)",
                self.block.start,
                self._capture_retries,
            )
            if self._capture_retries < _CAPTURE_MAX_RETRIES:
                self._capture_retries += 1
                self.set_timer(_CAPTURE_RETRY_DELAY, self._capture)
            else:
                logger.warning(
                    "capture gave up on block at %d after %d attempts",
                    self.block.start,
                    self._capture_retries,
                )
            return

        self._owners = owners
        self._bounds = bounds
        self._rendered_plain = "".join(rendered_parts)
        # Pristine snapshots for restoration, taken BEFORE any styling.
        self._pristine = list(owners_content(self))
        self._anchors = self._build_alignment(
            to_plain_text(self.block.markdown), self._rendered_plain
        )
        self._mapped = True

        logger.debug(
            "captured block@%d: %d children, src_plain=%d rendered=%d",
            self.block.start,
            len(self._owners),
            len(to_plain_text(self.block.markdown)),
            len(self._rendered_plain),
        )

    # ------------------------------------------------------------- alignment

    @staticmethod
    def _build_alignment(source: str, rendered: str) -> list[tuple[int, int, bool]]:
        """Map source-plain offsets to rendered offsets.

        Returns a sorted list of (source_offset, rendered_offset, exact)
        anchors. Between two consecutive anchors that came from the same
        'equal' region the mapping is exact; anywhere else callers should
        treat the result as an approximation and anchor on the match text.
        """
        matcher = SequenceMatcher(None, source, rendered, autojunk=False)
        anchors: list[tuple[int, int, bool]] = [(0, 0, False)]

        for tag, a1, a2, b1, b2 in matcher.get_opcodes():
            if tag == "equal":
                # Every position inside is exactly mappable.
                anchors.append((a1, b1, True))
                anchors.append((a2, b2, True))
            elif tag == "replace":
                # Content differs on both sides; endpoints are the best guess.
                anchors.append((a1, b1, False))
                anchors.append((a2, b2, False))
            elif tag == "delete":
                # Source text with no rendered counterpart (e.g. stripped URL).
                anchors.append((a1, b1, False))
                anchors.append((a2, b1, False))
            else:  # insert
                # Rendered text with no source counterpart (e.g. list bullets);
                # a range of source offsets collapses to one rendered offset.
                anchors.append((a1, b1, False))
                anchors.append((a1, b2, False))

        # Sort by source offset and drop duplicates, keeping the LAST entry
        # for a repeated source offset (so inserts push the mapping forward).
        anchors.sort(key=lambda a: a[0])
        deduped: list[tuple[int, int, bool]] = []
        for anchor in anchors:
            if deduped and deduped[-1][0] == anchor[0]:
                deduped[-1] = anchor
            else:
                deduped.append(anchor)
        return deduped

    def _src_to_rendered(self, src_offset: int) -> int:
        """Approximate mapping of one source-plain offset to rendered coords."""
        if not self._anchors:
            return src_offset
        best = self._anchors[0]
        for anchor in self._anchors:
            if anchor[0] <= src_offset:
                best = anchor
            else:
                break
        # Linear extrapolation is only meaningful inside equal regions;
        # elsewhere the caller anchors on text, so a plain endpoint map is fine.
        drift = src_offset - best[0]
        return best[1] + (drift if best[2] else 0)

    # -------------------------------------------------------------- highlight

    def highlight(self, start: int, length: int, text: str = "") -> None:
        """Highlight a span in block-local plain coordinates.

        ``text`` is the actual matched string; when given, it is located in
        the rendered text near the mapped offset, which absorbs residual
        alignment drift. When omitted, the mapped span is used as-is.
        """
        self.clear_highlight()

        if not self._mapped:
            # Last chance: Markdown parsing may have finished without the
            # retry timer having fired again yet.
            self._capture()
        if not self._mapped:
            logger.warning(
                "highlight before capture (block@%d); ignoring",
                self.block.start,
            )
            return

        pieces = self._locate(start, length, text)
        if not pieces:
            logger.warning(
                "no rendered location for span [%d:%d] text=%r",
                start,
                start + length,
                text,
            )
            return

        for owner_index, local_start, local_end in pieces:
            content = self._owner_content(owner_index)
            styled = self._stylize(content, local_start, local_end)
            if styled is not None:
                # PUBLIC repaint channel: Static.update() runs the full
                # content->visual pipeline, unlike a bare ``_content`` write.
                self._owners[owner_index].update(styled)

        self._lit = True

        # Make sure the first highlighted piece is on screen; ReaderScreen
        # additionally scrolls the whole widget into view.
        self._owners[pieces[0][0]].scroll_visible(animate=False)

    def _locate(self, start: int, length: int, text: str) -> list[tuple[int, int, int]]:
        """Resolve (start, length, text) to per-owner (index, local_start, local_end)."""
        rendered_len = len(self._rendered_plain)
        approx = self._src_to_rendered(start)

        span: Optional[tuple[int, int]] = None

        if text:
            # Anchor on the real match text near the mapped offset. Growing
            # window: alignment is usually close, so this converges fast.
            pos = self._find_near(self._rendered_plain, text, approx)
            if pos is not None:
                span = (pos, pos + len(text))

        if span is None:
            # Fall back to the mapped span, clamped to the rendered text.
            span = (approx, min(approx + length, rendered_len))

        # Split the span across the children that own the characters.
        pieces: list[tuple[int, int, int]] = []
        for index, (child_start, child_end) in enumerate(self._bounds):
            local_start = max(span[0], child_start)
            local_end = min(span[1], child_end)
            if local_start < local_end:
                pieces.append(
                    (index, local_start - child_start, local_end - child_start)
                )
        return pieces

    @staticmethod
    def _find_near(haystack: str, needle: str, approx: int) -> Optional[int]:
        """Find ``needle`` in ``haystack``, preferring the occurrence
        closest to ``approx`` within the smallest working window.

        Uses nearest-occurrence selection (not ``str.find``'s first match)
        so duplicate words inside one block resolve to the intended one.
        """
        if not needle:
            return None
        for window in (64, 256, 1024, None):  # None = search everywhere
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

    @staticmethod
    def _stylize(content: Content, start: int, end: int) -> Optional[Content]:
        """Apply the highlight style, tolerating either API shape.

        Depending on the Textual version, Content.stylize either returns a
        new Content or mutates in place. Handle both; if anything goes wrong
        we log and skip rather than corrupting the widget.
        """
        try:
            result = content.stylize(HIGHLIGHT_STYLE, start, end)
            if isinstance(result, Content):
                return result
            # In-place variant: the mutation already happened on ``content``.
            return content
        except Exception:
            logger.exception("stylize failed on span [%d:%d]", start, end)
            return None

    # ------------------------------------------------------------ restoration

    def clear_highlight(self) -> None:
        """Remove any active highlight by restoring the pristine Contents.

        No identity gating: in this Textual version Static.update() does not
        rebind ``owner._content``, so an ``is not pristine`` check would
        silently skip the restore and leave highlights stuck on screen.
        Pushing every pristine Content unconditionally is idempotent and
        cheap (one update call per child, only while a highlight is lit).
        """
        if not self._lit or not self._mapped:
            return
        for index, owner in enumerate(self._owners):
            owner.update(self._pristine[index])
        self._lit = False

    # ------------------------------------------------------------- inspection

    def _owner_content(self, index: int) -> Content:
        return self._owners[index]._content

    @property
    def rendered_plain(self) -> str:
        """Concatenated rendered plain text (valid after capture)."""
        return self._rendered_plain

    @property
    def is_mapped(self) -> bool:
        return self._mapped


def owners_content(view: MarkdownBlockView) -> list[Content]:
    """Snapshot of the owners' Contents as they were at capture time.

    Separate helper so tests can monkeypatch content access if the private
    attribute ever changes shape in Textual.
    """
    return [owner._content for owner in view._owners]
