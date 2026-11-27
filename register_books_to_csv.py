from csv import DictWriter
from pathlib import Path


def meta2dict(path: Path) -> list:
    books = []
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

        books.append(book_dict)

    return books


def dict2csv(csv_out: Path, books: list[dict]) -> None:
    with open(csv_out, "w", newline="") as csv_file:
        field_names = ["Author", "Year", "Title", "Path"]
        writer = DictWriter(csv_file, fieldnames=field_names)

        writer.writeheader()
        for b in books:
            writer.writerow(b)


if __name__ == "__main__":
    path = Path(Path.cwd() / "books")
    books = meta2dict(path)

    csv_out = Path.cwd() / "books" / "collection.csv"
    dict2csv(csv_out, books)
