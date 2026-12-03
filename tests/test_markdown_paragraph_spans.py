"""Probe: can we inject highlight spans into Markdown's internals?

Run directly:  python tests/test_markdown_paragraph_spans.py
Expect log output on stdout; watch the TUI for visible highlighting.
"""

from textual.app import App, ComposeResult
from textual.content import Content, Span
from textual.widgets import Markdown

MARKDOWN = (
    "This is a paragraph containing the word wait somewhere.\n\n"
    "## A Heading\n\n"
    "Second paragraph with **bold text** and another *wait* here.\n"
)

TARGET = "wait"  # what we highlight
STYLE = "bold on magenta"


class SpanProbeApp(App):
    def compose(self) -> ComposeResult:
        yield Markdown(MARKDOWN, id="md")

    def on_mount(self) -> None:
        # call_later SCHEDULES the callback (returns bool, not awaitable).
        # By the time it runs, Markdown has built its internal blocks.
        self.call_later(self.inspect_paragraphs)

    def inspect_paragraphs(self) -> None:
        md = self.query_one(Markdown)
        print("\n=== CHILDREN ===")
        for child in md.walk_children():
            print(type(child).__name__)

            content = getattr(child, "_content", None)
            if content is None:
                continue

            print("FOUND _content:")
            print(repr(content.plain))  # the RENDERED string — count
            # offsets HERE, not in source!

            # --- strategy 1: mutate existing spans -----------------------
            try:
                text = content.plain
                start = text.find(TARGET)
                if start == -1:
                    print("target not present in rendered text")
                    continue

                content.spans.append(Span(start, start + len(TARGET), STYLE))
                child.set_content(content)
                print("STRATEGY 1: span appended — is it visible in the TUI?")

            except Exception as exc:
                print("STRATEGY 1 FAILED:", repr(exc))

                # --- strategy 2: rebuild content with markup -------------
                try:
                    marked = content.plain.replace(TARGET, f"[{STYLE}]{TARGET}[/]")
                    child.set_content(Content.from_markup(marked))
                    print("STRATEGY 2: rebuilt with markup — visible?")

                except Exception as exc2:
                    print("STRATEGY 2 ALSO FAILED:", repr(exc2))

            return  # one paragraph is enough for the probe


if __name__ == "__main__":
    SpanProbeApp().run()
