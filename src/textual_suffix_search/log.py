import logging

_logfile = "suffix-search.log"


def setup(filename: str = _logfile, level: int = logging.DEBUG) -> None:
    """Call once at startup, before the app runs."""
    handler = logging.FileHandler(filename, mode="w", encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    root = logging.getLogger("textual_suffix_search")
    root.setLevel(level)
    root.addHandler(handler)


def get(name: str = "textual_suffix_search") -> logging.Logger:
    return logging.getLogger(name)
