import csv
import re
from pathlib import Path


def to_plain_text(markdown: str) -> str:
    """Strip markdown syntax down to searchable plain text."""
    text = markdown
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)  # images
    text = re.sub(r"\[([^\]]*)\]\(.*?\)", r"\1", text)  # links -> label text
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"[*_`~]+", "", text)  # emphasis markers
    text = re.sub(r"^\s*[-+>]\s+", "", text, flags=re.MULTILINE)  # lists/quotes
    return text


def csv2list(path: Path) -> list:
    if not path.exists():
        raise FileNotFoundError(f"File {path} does not exist")

    rows = []
    with open(path, newline="") as csvfile:
        csv_reader = csv.reader(csvfile, delimiter=",")
        for row in csv_reader:
            rows.append(row)

    return rows


def load_document(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"File {path} does not exist")

    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class CSVExporter:
    @staticmethod
    def collect_book_meta(path: Path) -> list[dict]:
        if not path.is_dir():
            raise NotADirectoryError(f"Path is not a directory!\n -> {path}")

        books_meta = []
        for book in path.rglob(pattern="*.md"):
            book_dict = {"Path": book.relative_to(Path.cwd())}

            with open(file=book, mode="r") as f:
                line = ""
                while not line.startswith("---"):
                    line = f.readline()
                    if line.startswith("# Title:"):
                        book_dict["Title"] = line.removeprefix("# Title:").strip()
                    if line.startswith("## Author:"):
                        book_dict["Author"] = line.removeprefix("## Author:").strip()
                    if line.startswith("## Year:"):
                        book_dict["Year"] = line.removeprefix("## Year:").strip()

            books_meta.append(book_dict)

        return books_meta

    @staticmethod
    def to_csv(csv_out: Path, books_meta: list[dict]) -> None:
        with open(csv_out, "w", newline="") as csv_file:
            field_names = ["Author", "Year", "Title", "Path"]
            writer = csv.DictWriter(csv_file, fieldnames=field_names)

            writer.writeheader()
            for b in books_meta:
                writer.writerow(b)


if __name__ == "__main__":
    path = Path(Path.cwd() / "books" / "Emma Goldman" / "Anarchism and Other Essays.md")
    print(path)

    doc = load_document(path)
    print(doc)
