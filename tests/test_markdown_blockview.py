"""Tests for the slimmed MarkdownBlockView.

Pure logic tests (_find_near, _stylize, span splitting against a
hand-fed fake view) run without an app; the integration tests mount a
real Markdown widget and verify highlight/clear through Static.update()
calls, which is the public repaint channel the widget uses.
"""

import pytest
from textual.app import App, ComposeResult
from textual.content import Content
from textual.widgets import Static

from textual_suffix_search.blocks import TextBlock
from textual_suffix_search.utils import to_plain_text
from textual_suffix_search.widgets import MarkdownBlockView


class TestFindNear:
    def test_finds_needle_near_approximation(self):
        haystack = "drunk " + "x" * 200 + " fish " + "y" * 200
        expected = len("drunk ") + 200 + 1
        assert MarkdownBlockView._find_near(haystack, "fish", 150) == expected

    def test_prefers_occurrence_closest_to_approximation(self):
        # Constructed so the occurrences can't be miscounted:
        # "ab" at index 0 only, filler of 6, "ab" again, filler of 6.
        filler = "-" * 6  # '-' never forms part of a match
        haystack = "ab" + filler + "ab" + filler + "xx"
        # Positions of "ab": 0 and 8. approx = 7 -> nearest is 8 (first-hit = 0).
        assert MarkdownBlockView._find_near(haystack, "ab", 7) == 8

    def test_finds_needle_far_from_approximation_via_bigger_window(self):
        haystack = "start " + "m" * 3000 + " target end"
        expected = haystack.index("target")
        # Window growth 64 -> 256 -> 1024 -> global must eventually reach it.
        assert MarkdownBlockView._find_near(haystack, "target", 5) == expected

    def test_missing_needle_returns_none(self):
        assert MarkdownBlockView._find_near("not here", "zebra", 0) is None

    def test_empty_needle_returns_none(self):
        assert MarkdownBlockView._find_near("whatever", "", 0) is None


class TestStylize:
    def test_stylize_returns_new_content_with_style(self):
        # Pinned behaviour for the installed Textual version (8.2.8):
        # Content is immutable, stylize returns a NEW Content.
        content = Content("hello world")
        styled = MarkdownBlockView._stylize(content, 0, 5)

        assert styled is not None
        assert styled is not content  # immutability: new object
        assert styled.plain == "hello world"  # text unchanged
        assert any("magenta" in str(span.style) for span in styled.spans)

    def test_stylize_is_safe_on_bad_spans(self):
        # An unreasonable span must not corrupt anything: either Content
        # clips it or the wrapper logs-and-skips (returns None).
        content = Content("short")
        styled = MarkdownBlockView._stylize(content, 0, 10_000)
        assert styled is None or styled.plain == "short"


# ----------------------------------------------------------------
# fake views
# ----------------------------------------------------------------


class FakeOwner:
    """Stands in for a rendered child widget; records update() payloads."""

    def __init__(self, pristine: Content):
        self.pristine = pristine
        self.updated: list[Content] = []

    def update(self, content: Content) -> None:
        self.updated.append(content)

    def scroll_visible(self, animate: bool = True) -> None:
        pass


def _fake_ready_view(rendered: str, bounds: list[tuple[int, int]]) -> MarkdownBlockView:
    """Build a MarkdownBlockView with hand-fed state (no app needed).

    ``bounds`` are plain-text [start, end) ranges per fake child; each
    child's pristine content is the corresponding substring.
    """
    view = MarkdownBlockView(TextBlock(rendered, 0, len(rendered)))
    view._plain = rendered
    view._bounds = bounds
    view._owners = [FakeOwner(Content(rendered[lo:hi])) for lo, hi in bounds]
    view._pristine = [owner.pristine for owner in view._owners]
    view._ready = True
    return view


class TestHighlightOnFakeView:
    """highlight()/clear_highlight() span logic, without mounting an app."""

    def test_highlight_inside_single_child(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(5, 2, "bb")

        updated = view._owners[1].updated
        assert len(updated) == 1
        styled = updated[0]
        assert styled.plain == "bbbb"
        assert any("magenta" in str(span.style) for span in styled.spans)
        assert view._owners[0].updated == []

    def test_highlight_crossing_child_boundary_updates_both(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(3, 2, "ab")  # one char in each child

        assert len(view._owners[0].updated) == 1
        assert len(view._owners[1].updated) == 1
        for owner in view._owners:
            assert any("magenta" in str(s.style) for s in owner.updated[0].spans)

    def test_unknown_text_highlights_nothing(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(2, 3, "zzz")  # does not occur in rendered text

        assert all(owner.updated == [] for owner in view._owners)
        assert not view._lit

    def test_empty_text_raises_value_error(self):
        view = _fake_ready_view("aaaabbbb", [(0, 8)])

        with pytest.raises(ValueError):
            view.highlight(0, 4, "")

    def test_offset_absorbs_drift_via_text_anchor(self):
        # Caller passes a source-plain offset that is too low by 30 chars
        # (drift from stripped markdown); anchoring on the text still finds
        # the intended occurrence inside the first window.
        drift = 30
        haystack = "z" * drift + "middle tockandroll tail"
        view = _fake_ready_view(haystack, [(0, len(haystack))])

        approx = haystack.index("tockandroll") - drift  # deliberately wrong
        view.highlight(approx, len("tockandroll"), "tockandroll")

        styled = view._owners[0].updated[0]
        span = next(s for s in styled.spans if "magenta" in str(s.style))
        assert span.start == haystack.index("tockandroll")
        assert span.end == span.start + len("tockandroll")

    def test_clear_highlight_restores_pristine_everywhere(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(3, 2, "ab")
        view.clear_highlight()

        assert all(owner.updated[-1] is owner.pristine for owner in view._owners)
        assert not view._lit

    def test_clear_without_highlight_is_a_noop(self):
        view = _fake_ready_view("aaaabbbb", [(0, 8)])

        view.clear_highlight()

        assert view._owners[0].updated == []


# ---------------------------------------------------------------
# integration
# ---------------------------------------------------------------

MD = "# Chapter\n\nOne **sharp** sword and a [link](https://example.com) hit.\n"


class Viewer(App):
    """Minimal app hosting one MarkdownBlockView at block offset 0."""

    def __init__(self, markdown: str) -> None:
        super().__init__()
        self._markdown = markdown
        self.view: MarkdownBlockView | None = None

    def compose(self) -> ComposeResult:
        block = TextBlock(self._markdown, 0, len(to_plain_text(self._markdown)))
        self.view = MarkdownBlockView(block)
        yield self.view


async def wait_ready(pilot, view: MarkdownBlockView, tries: int = 200) -> None:
    """Pump the event loop until Markdown's parsing + capture completed."""
    for _ in range(tries):
        if view._ready:
            return
        await pilot.pause()
    raise AssertionError("MarkdownBlockView never finished capturing")


class TestIntegration:
    @pytest.fixture
    def update_spy(self, monkeypatch):
        """Record every Static.update(content) call made on any widget."""
        calls: list[tuple[object, Content]] = []
        original = Static.update

        def spy(self, content):
            calls.append((self, content))
            return original(self, content)

        monkeypatch.setattr(Static, "update", spy)
        return calls

    @staticmethod
    def _styled_owners(calls):
        """Owners whose update() received Content carrying a magenta span."""
        owners = []
        for owner, content in calls:
            if any("magenta" in str(span.style) for span in content.spans):
                if owner not in owners:
                    owners.append(owner)
        return owners

    @pytest.mark.asyncio
    async def test_capture_collects_children(self):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_ready(pilot, view)

            assert view._plain
            assert "sharp" in view._plain
            assert "https://" not in view._plain  # URL is stripped
            assert len(view._owners) == len(view._pristine) > 0

    @pytest.mark.asyncio
    async def test_highlight_and_clear_roundtrip(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_ready(pilot, view)

            src_plain = to_plain_text(MD)
            local = src_plain.index("sharp")

            view.highlight(local, len("sharp"), "sharp")
            await pilot.pause()

            owners = self._styled_owners(update_spy)
            assert owners, "highlight() must restyle at least one child via update()"
            assert set(owners) <= set(view._owners)

            update_spy.clear()
            view.clear_highlight()
            await pilot.pause()

            assert update_spy, "clear_highlight() must push pristine contents"
            assert self._styled_owners(update_spy) == [], (
                "clear_highlight() must remove every magenta span"
            )

    @pytest.mark.asyncio
    async def test_highlight_lazy_capture(self, update_spy):
        """No wait_ready: highlight() must trigger capture itself and work."""
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view

            src_plain = to_plain_text(MD)
            local = src_plain.index("Chapter")

            view.highlight(local, len("Chapter"), "Chapter")
            await pilot.pause()

            assert view._ready, "lazy capture must complete"
            assert self._styled_owners(update_spy), (
                "highlight with lazy capture must restyle via update()"
            )

    @pytest.mark.asyncio
    async def test_unknown_text_highlights_nothing(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_ready(pilot, view)

            view.highlight(0, 5, "zebra")  # not present anywhere
            await pilot.pause()
            assert self._styled_owners(update_spy) == []

    @pytest.mark.asyncio
    async def test_bad_offset_still_anchors_on_text(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_ready(pilot, view)

            # Garbage offset, but the text exists: _find_near grows its
            # window to global and still locates the match. Offsets are
            # advisory; the matched text is the anchor.
            view.highlight(10**7, 5, "Chapter")
            await pilot.pause()

            owners = self._styled_owners(update_spy)
            assert len(owners) == 1
            assert isinstance(type(owners[0]).__mro__, tuple)  # keep simple:
            assert owners[0] is view._owners[0]  # the heading child
