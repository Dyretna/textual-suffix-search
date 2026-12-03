"""Tests for MarkdownBlockView.

Pure logic tests (alignment, near-find, stylize, locate) run without an
app; the integration tests mount a real Markdown widget in a real app
and verify highlight/clear behaviour through Static.update() calls.
"""

from types import SimpleNamespace

import pytest
from textual.app import App, ComposeResult
from textual.content import Content
from textual.widgets import Static

from textual_suffix_search.blocks import TextBlock
from textual_suffix_search.utils import to_plain_text
from textual_suffix_search.widgets import MarkdownBlockView


class TestBuildAlignment:
    def test_bold_markers_removed(self):
        # "**fet**" (6 chars) collapses to "fet" (3 chars): offsets after the
        # bold text shift by -3, and the mapping must account for that.
        source = "Hej **fet** värld"
        rendered = "Hej fet värld"
        anchors = MarkdownBlockView._build_alignment(source, rendered)

        view = MarkdownBlockView(TextBlock(source, 0, len(source)))
        view._anchors = anchors

        assert view._src_to_rendered(6) == 4  # start of "fet"
        assert view._src_to_rendered(11) == 7  # start of " värld"
        assert view._src_to_rendered(16) == 12  # final "d"

    def test_link_collapses_to_label(self):
        # "[dok](u.md)" (11 chars) -> "dok": offsets after it shift by -8.
        source = "se [dok](u.md) nu"
        rendered = "se dok nu"
        anchors = MarkdownBlockView._build_alignment(source, rendered)

        view = MarkdownBlockView(TextBlock(source, 0, len(source)))
        view._anchors = anchors

        assert view._src_to_rendered(4) == 3  # "dok"
        assert view._src_to_rendered(14) == 6  # " nu"

    def test_heading_marker_deleted(self):
        source = "# Titel\nBrödtext"
        rendered = "Titel\nBrödtext"
        anchors = MarkdownBlockView._build_alignment(source, rendered)

        view = MarkdownBlockView(TextBlock(source, 0, len(source)))
        view._anchors = anchors

        assert view._src_to_rendered(2) == 0  # start of "Titel"
        assert view._src_to_rendered(8) == 6  # start of "Brödtext"

    def test_replaced_region_maps_by_endpoints(self):
        source = "one two five"
        rendered = "one 2 five"
        anchors = MarkdownBlockView._build_alignment(source, rendered)

        view = MarkdownBlockView(TextBlock(source, 0, len(source)))
        view._anchors = anchors

        assert view._src_to_rendered(8) == 6  # 'f' in "five"

    def test_anchor_offsets_are_monotonic(self):
        source = "# A\n\nlite **fet** text och en [länk](x.y) samt \\_escape_\n"
        rendered = "A\n\nlite fet text och en länk samt _escape_\n"
        anchors = MarkdownBlockView._build_alignment(source, rendered)

        srcs = [a[0] for a in anchors]
        rnds = [a[1] for a in anchors]
        assert srcs == sorted(srcs)
        assert all(b <= c for b, c in zip(rnds, rnds[1:]))

    def test_exact_flag_only_inside_equal_regions(self):
        source = "Hej **fet** värld"
        rendered = "Hej fet värld"
        anchors = dict(
            (a, e) for a, _, e in MarkdownBlockView._build_alignment(source, rendered)
        )
        # (4, 4) is the boundary where '**' was deleted -> not exact
        assert anchors[4] is False
        # (6, 4) starts the 'equal' region holding "fet" -> exact
        assert anchors[6] is True
        # (11, 7) starts the equal region holding " värld" -> exact
        assert anchors[11] is True


class TestFindNear:
    def test_finds_needle_near_approximation(self):
        haystack = "fylla " + "x" * 200 + " abborre " + "y" * 200
        expected = len("fylla ") + 200 + 1
        assert MarkdownBlockView._find_near(haystack, "abborre", 150) == expected

    def test_finds_needle_far_from_approximation_via_bigger_window(self):
        haystack = "start " + "m" * 3000 + " måltavla slut"
        expected = haystack.index("måltavla")
        # Window growth 64 -> 256 -> 1024 -> global must eventually reach it.
        assert MarkdownBlockView._find_near(haystack, "måltavla", 5) == expected

    def test_missing_needle_returns_none(self):
        assert MarkdownBlockView._find_near("finns inte här", "zebra", 0) is None

    def test_empty_needle_returns_none(self):
        assert MarkdownBlockView._find_near("vilket som helst", "", 0) is None


class TestStylize:
    def test_stylize_produces_styled_content(self):
        content = Content("hello world")
        styled = MarkdownBlockView._stylize(content, 0, 5)

        assert styled is not None
        assert styled.plain == "hello world"  # text must be unchanged
        # The style must be recorded somewhere on the content.
        assert any("magenta" in str(span.style) for span in styled.spans)

    def test_stylize_is_safe_on_bad_spans(self):
        # Out-of-range spans should not corrupt anything; the wrapper either
        # succeeds (Content tolerates clipping) or logs-and-skips.
        content = Content("short")
        styled = MarkdownBlockView._stylize(content, 0, 10_000)
        assert styled is None or styled.plain == "short"


def _fake_mapped_view(source: str, rendered: str, bounds: list[tuple[int, int]]):
    """Build a MarkdownBlockView with hand-fed state (no app needed)."""
    view = MarkdownBlockView(TextBlock(source, 0, len(source)))
    view._owners = [SimpleNamespace(_content=None) for _ in bounds]
    view._bounds = bounds
    view._rendered_plain = rendered
    view._anchors = view._build_alignment(source, rendered)
    view._mapped = True
    return view


class TestLocate:
    def test_span_crossing_child_boundary_is_split(self):
        view = _fake_mapped_view("aaaabbbb", "aaaabbbb", bounds=[(0, 4), (4, 8)])
        # "ab" sits at 3..5, i.e. 1 char in child 0 and 1 char in child 1.
        pieces = view._locate(3, 2, "ab")
        assert pieces == [(0, 3, 4), (1, 0, 1)]

    def test_span_inside_single_child(self):
        view = _fake_mapped_view("aaaabbbb", "aaaabbbb", bounds=[(0, 4), (4, 8)])
        pieces = view._locate(5, 2, "bb")
        assert pieces == [(1, 1, 3)]

    def test_span_clamped_to_rendered_length(self):
        view = _fake_mapped_view("aaaabbbb", "aaaabbbb", bounds=[(0, 4), (4, 8)])
        # Position 6 + 10 chars would overrun the document; must clamp to 8.
        pieces = view._locate(6, 10, "bb")
        assert pieces == [(1, 2, 4)]

    def test_offset_beyond_document_yields_no_pieces(self):
        view = _fake_mapped_view("aaaabbbb", "aaaabbbb", bounds=[(0, 4), (4, 8)])
        assert view._locate(100, 4, "") == []

    def test_locate_uses_source_alignment_when_text_unknown(self):
        # Drifted source: bold markers present in source, absent in rendered.
        view = _fake_mapped_view(
            "Hej **fet** värld",
            "Hej fet värld",
            bounds=[(0, 13)],
        )
        # local offset of "värld" in source plain = 12; without match text
        # the mapping must still move it to the right rendered position.
        pieces = view._locate(12, 5, "")
        assert pieces == [(0, 8, 13)]


MD = "# Kapitel\n\nEtt **vasst** svärd och en [länk](https://exempel.se) hit.\n"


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


async def wait_mapped(pilot, view: MarkdownBlockView, tries: int = 200) -> None:
    """Pump the event loop until call_after_refresh has run _capture."""
    for _ in range(tries):
        if view.is_mapped:
            return
        await pilot.pause()
    raise AssertionError("MarkdownBlockView never finished capturing")


class TestIntegration:
    @pytest.fixture
    def update_spy(self, monkeypatch):
        """Record every Static.update(content) call made on any widget.

        Since the switch to Static.update() as the repaint channel, owner
        ._content identity is no longer a valid proxy for "was styled";
        these tests inspect the Content passed to update() instead.
        """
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
            await wait_mapped(pilot, view)

            assert view.rendered_plain
            assert "vasst" in view.rendered_plain
            assert "https://" not in view.rendered_plain  # URL is stripped
            assert len(view._owners) == len(view._pristine) > 0

    @pytest.mark.asyncio
    async def test_highlight_and_clear_roundtrip(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_mapped(pilot, view)

            src_plain = to_plain_text(MD)
            local = src_plain.index("vasst")

            view.highlight(local, len("vasst"), "vasst")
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
    async def test_highlight_without_text_uses_offset_mapping(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_mapped(pilot, view)

            src_plain = to_plain_text(MD)
            local = src_plain.index("vasst")

            # No match text supplied: falls back to the alignment mapping.
            view.highlight(local, len("vasst"), "")
            await pilot.pause()
            assert self._styled_owners(update_spy), (
                "offset-only highlight must still restyle via update()"
            )

    @pytest.mark.asyncio
    async def test_highlight_lazy_capture(self, update_spy):
        """No wait_mapped: highlight() must trigger capture itself and work."""
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view

            src_plain = to_plain_text(MD)
            local = src_plain.index("Kapitel")

            view.highlight(local, len("Kapitel"), "Kapitel")
            await pilot.pause()

            assert view.is_mapped, "lazy capture must complete"
            assert self._styled_owners(update_spy), (
                "highlight with lazy capture must restyle via update()"
            )

    @pytest.mark.asyncio
    async def test_highlight_out_of_range_does_not_crash(self, update_spy):
        app = Viewer(MD)
        async with app.run_test() as pilot:
            view = app.view
            await wait_mapped(pilot, view)

            view.highlight(10**7, 5, "")  # far beyond the block
            await pilot.pause()
            assert self._styled_owners(update_spy) == []
