# Textual Suffix Search

A terminal-based book reader built with Textual, featuring interactive substring search powered by a skiplist-backed suffix index.

The project was initiated as part of a study in Pat Morins *Open Datastructures* (exercise 4.14), and explores how a theoretically efficient data structure can be integrated into a practical user interface, with particular focus on text indexing, rendering, and offset management.

![example](example.png)

## Exercise Description (4.14)

Using an SSet as your underlying structure, design and implement an application that reads a text file and allows interactive search for any substring contained in the text.

The key observation is that every substring is a prefix of some suffix, so storing all suffixes is sufficient. In this implementation, each suffix is represented only by its starting position in the text and stored inside a skiplist-based sorted set.

Searching consists of:

```text
query
  ↓
first suffix >= query
  ↓
walk forward while suffixes still match
```

This gives responsive incremental search even for large books.

## Installation
Requires Python 3.14 or later.

Clone the repository:

```bash
git clone https://github.com/Dyretna/textual-suffix-search.git
cd textual-suffix-search
```

Create and activate a virtual environment:
```bash
python -m venv .venv
```

Linux/macOS:
```bash
source .venv/bin/activate
```

Windows:
```bash
.venv\Scripts\activate
```

Install the application:
```bash
pip install .
```

For development and testing:
```bash
pip install -e ".[dev]"
```


## Running

```bash
suffix-search
```

```bash
python -m textual_suffix_search
```

Development mode:

```bash
textual run --dev textual_suffix_search.app:ReaderApp
```

Run tests:

```bash
pytest
```

## Project Structure

```text
textual_suffix_search/

├── screens/
│   ├── home.py
│   └── reader.py
│   └── strings.py
│
├── search/
│   ├── indexer.py
│   └── sset/
│
├── widgets/
│   ├── block_view.py
│   └── search_bar.py
│
├── app.py
├── blocks.py
└── utils.py
```

## Learning Process

The skiplist and suffix-index portions of this project came directly from working through *Open Data Structures*. That part was relatively straightforward.

The more interesting challenge was connecting the data structure to a real user interface.

The search engine produces character offsets. A reader, however, works with rendered text on screen. Mapping:

```text
offset
  ↓
document location
  ↓
visible widget
```

turned out to be the hardest part of the entire project. Markdown introduces a second coordinate system: the original source text and the rendered representation. Formatting markers may disappear, while certain elements may be transformed during rendering. Consequently, source offsets cannot always be mapped directly to visible text positions.

To solve this, documents are split into blocks before rendering. Each block records its starting position in the searchable text, which allows search hits to be mapped back to their visible location using binary search.

I experimented with two approaches.

The first rendered plain text only. This made highlighting trivial because the search index and the displayed text used the same coordinate system.

The second, and ultimately preferred, approach preserved Markdown rendering. This provided a far better reading experience but introduced offset drift, since Markdown formatting removes or transforms characters before display. In the end, the solution relies on block-based rendering, careful offset accounting, and what might be considered a mildly questionable amount of digging around in Textual's internal Markdown implementation.

The project ended up teaching me at least as much about UI architecture, rendering pipelines, and text processing as it did about data structures. While substring searches remain responsive, loading and navigating larger books becomes noticeably slower. This suggests that the main performance bottleneck lies in document preparation, block rendering, and widget management rather than in the suffix index itself.

As I'm interested in learning more about how to build fast and responsive user interfaces, any suggestions for improvement are very welcome.
For now, no more features will be added though.


## AI Assistance

AI tools were used extensively as a design-review and learning aid throughout the project.

Suggestions were treated as proposals rather than answers: discussed, tested, rejected when necessary, and incorporated when they improved the design. The final architecture, implementation decisions, debugging, and test validation were my responsibility.

One of the most useful outcomes of those discussions was discovering that suffix indexing itself was not the difficult problem. Keeping offsets meaningful across indexing, rendering, scrolling, and highlighting was.
