import csv
from pathlib import Path


def csv2list(path: Path) -> list:
    if not path.exists():
        raise FileExistsError(f"File {path} does not exist")

    rows = []
    with open(path, newline="") as csvfile:
        csv_reader = csv.reader(csvfile, delimiter=",")
        for row in csv_reader:
            rows.append(row)

    return rows


def load_document(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return "\n".join([row for row in f.readlines()])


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


def to_csv(csv_out: Path, books: list[dict]) -> None:
    with open(csv_out, "w", newline="") as csv_file:
        field_names = ["Author", "Year", "Title", "Path"]
        writer = csv.DictWriter(csv_file, fieldnames=field_names)

        writer.writeheader()
        for b in books:
            writer.writerow(b)


if __name__ == "__main__":
    # path = Path(Path.cwd() / "books")
    # books = meta2dict(path)

    # csv_out = Path.cwd() / "books" / "collection.csv"
    # to_csv(csv_out, books)

    path = Path(Path.cwd() / "books" / "Emma Goldman" / "Anarchism and Other Essays.md")
    print(path)

    doc = load_document(path)
    print(doc)
