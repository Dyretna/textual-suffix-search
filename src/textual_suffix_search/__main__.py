import sys

from . import log
from .app import ReaderApp


def main() -> None:
    log.setup()
    app = ReaderApp()
    app.run()
    sys.exit(app.return_code or 0)


if __name__ == "__main__":
    main()
