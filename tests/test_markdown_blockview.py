"""Tests for MarkdownBlockView.

Pure logic tests (_find_near and highlighting span distribution against a
hand-fed fake view) run without an app. Integration tests mount a real
MarkdownBlockView and verify highlighting and restoration through
Static.update(), which is the public repaint channel used by the widget.
"""

import pytest
from textual.app import App, ComposeResult
from textual.content import Content
from textual.widgets import Static

from textual_suffix_search.blocks import TextBlock
from textual_suffix_search.utils import to_plain_text
from textual_suffix_search.widgets import MarkdownBlockView
from textual_suffix_search.widgets.block_view import Segment

# ------------------------------------------------------------------
# _find_near
# ------------------------------------------------------------------


class TestFindNear:
    def test_finds_needle_near_approximation(self):
        haystack = "drunk " + "x" * 200 + " fish " + "y" * 200
        expected = len("drunk ") + 200 + 1

        assert MarkdownBlockView._find_near(haystack, "fish", 150) == expected

    def test_prefers_occurrence_closest_to_approximation(self):
        filler = "-" * 6
        haystack = "ab" + filler + "ab" + filler + "xx"

        assert MarkdownBlockView._find_near(haystack, "ab", 7) == 8

    def test_finds_needle_far_from_approximation_via_bigger_window(self):
        haystack = "start " + "m" * 3000 + " target end"
        expected = haystack.index("target")

        assert MarkdownBlockView._find_near(haystack, "target", 5) == expected

    def test_missing_needle_returns_none(self):
        assert MarkdownBlockView._find_near("not here", "zebra", 0) is None

    def test_empty_needle_returns_none(self):
        assert MarkdownBlockView._find_near("whatever", "", 0) is None


# ------------------------------------------------------------------
# fake views
# ------------------------------------------------------------------


class FakeOwner:
    """Stand-in for a rendered Markdown child widget."""

    def __init__(self, pristine: Content):
        self.pristine = pristine
        self.updated: list[Content] = []
        self.scrolled = False

    def update(self, content: Content) -> None:
        self.updated.append(content)

    def scroll_visible(self, animate: bool = True) -> None:
        self.scrolled = True


def _fake_ready_view(rendered: str, bounds: list[tuple[int, int]]) -> MarkdownBlockView:
    """Build a MarkdownBlockView with synthetic captured state."""

    view = MarkdownBlockView(TextBlock(rendered, 0, len(rendered)))

    view._plain = rendered

    segments: list[Segment] = []

    for start, end in bounds:
        pristine = Content(rendered[start:end])
        owner = FakeOwner(pristine)

        segments.append(
            Segment(
                widget=owner,
                pristine=pristine,
                start=start,
                end=end,
            )
        )

    view._segments = segments
    view._ready = True

    return view


# ------------------------------------------------------------------
# highlight logic
# ------------------------------------------------------------------


class TestHighlightOnFakeView:
    """highlight()/clear_highlight() span logic, without mounting an app."""

    def test_highlight_inside_single_child(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])
        view.highlight(5, 2, "bb")
        owner = view._segments[1].widget

        assert len(owner.updated) == 1

        styled = owner.updated[0]

        assert styled.plain == "bbbb"
        assert any("magenta" in str(span.style) for span in styled.spans)
        assert view._segments[0].widget.updated == []

    def test_highlight_crossing_child_boundary_updates_both(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(3, 2, "ab")

        for segment in view._segments:
            owner = segment.widget

            assert len(owner.updated) == 1
            assert any("magenta" in str(span.style) for span in owner.updated[0].spans)

    def test_unknown_text_highlights_nothing(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(2, 3, "zzz")

        assert all(segment.widget.updated == [] for segment in view._segments)
        assert not view._lit

    def test_empty_text_raises_value_error(self):
        view = _fake_ready_view("aaaabbbb", [(0, 8)])

        with pytest.raises(ValueError):
            view.highlight(0, 4, "")

    def test_offset_absorbs_drift_via_text_anchor(self):
        drift = 30

        haystack = "z" * drift + "middle tockandroll tail"
        view = _fake_ready_view(haystack, [(0, len(haystack))])
        approx = haystack.index("tockandroll") - drift
        view.highlight(approx, len("tockandroll"), "tockandroll")
        styled = view._segments[0].widget.updated[0]

        span = next(s for s in styled.spans if "magenta" in str(s.style))

        assert span.start == haystack.index("tockandroll")
        assert span.end == span.start + len("tockandroll")

    def test_clear_highlight_restores_pristine_everywhere(self):
        view = _fake_ready_view("aaaabbbb", [(0, 4), (4, 8)])

        view.highlight(3, 2, "ab")
        view.clear_highlight()

        assert all(
            segment.widget.updated[-1] is segment.pristine for segment in view._segments
        )

        assert not view._lit

    def test_clear_without_highlight_is_a_noop(self):
        view = _fake_ready_view("aaaabbbb", [(0, 8)])

        view.clear_highlight()

        assert view._segments[0].widget.updated == []


# ------------------------------------------------------------------
# integration
# ------------------------------------------------------------------


MD = "# Chapter\n\nOne **sharp** sword and a link) hit.\n"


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
            assert len(view._segments) > 0

    @pytest.mark.asyncio
    async def test_highlight_and_clear_roundtrip(self, update_spy):
        app = Viewer(MD)

        async with app.run_test() as pilot:
            view = app.view

            await wait_ready(pilot, view)

            source_plain = to_plain_text(MD)
            local = source_plain.index("sharp")
            view.highlight(local, len("sharp"), "sharp")

            await pilot.pause()

            owners = self._styled_owners(update_spy)
            assert owners

            update_spy.clear()
            view.clear_highlight()

            await pilot.pause()

            assert update_spy
            assert self._styled_owners(update_spy) == []

    @pytest.mark.asyncio
    async def test_highlight_lazy_capture(self, update_spy):
        app = Viewer(MD)

        async with app.run_test() as pilot:
            view = app.view
            local = to_plain_text(MD).index("Chapter")
            view.highlight(local, len("Chapter"), "Chapter")

            await pilot.pause()

            assert view._ready
            assert self._styled_owners(update_spy)

    @pytest.mark.asyncio
    async def test_unknown_text_highlights_nothing(self, update_spy):
        app = Viewer(MD)

        async with app.run_test() as pilot:
            view = app.view

            await wait_ready(pilot, view)

            view.highlight(0, 5, "zebra")

            await pilot.pause()

            assert self._styled_owners(update_spy) == []

    @pytest.mark.asyncio
    async def test_bad_offset_still_anchors_on_text(self, update_spy):
        app = Viewer(MD)

        async with app.run_test() as pilot:
            view = app.view

            await wait_ready(pilot, view)

            view.highlight(10**7, 5, "Chapter")

            await pilot.pause()

            owners = self._styled_owners(update_spy)

            assert len(owners) == 1
            assert owners[0] is view._segments[0].widget
