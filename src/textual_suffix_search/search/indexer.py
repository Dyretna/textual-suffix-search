"""Suffix index built on SkiplistSSet.

Every substring of `text` is a prefix of some suffix, so we store
all N suffixes (one integer each) in a sorted set. Searching for a
query then means: jump to the first suffix >= query, walk forward
while suffixes still start with the query.
"""

from .sset.skiplist_sset import SkiplistSSet


class Suffix:
    """One suffix of a text, represented by its start position.

    Never creates substring copies: comparisons walk the shared
    text letter by letter.
    """

    __slots__ = ("pos", "text")

    def __init__(self, pos: int, text: str):
        self.pos = pos
        self.text = text

    # ---- comparison machinery ------------------------------------
    #
    # The skiplist only ever evaluates  node.x < x  and  node.x == x
    # with a stored Suffix on the LEFT. The right side is either
    # another Suffix (during add/remove) or a raw query string
    # (during search). Both cases are handled here.

    def __lt__(self, other: Suffix | str) -> bool:
        i = self.pos
        t = self.text
        n = len(t)
        if isinstance(other, Suffix):
            j, ot, m = other.pos, other.text, len(other.text)
        else:  # plain string (a query)
            j, ot, m = 0, other, len(other)
        while i < n and j < m:
            if t[i] != ot[j]:
                return t[i] < ot[j]  # first difference decides
            i += 1
            j += 1
        # Someone ran out of letters:
        #   self ended first  -> self is a prefix of other -> self <
        #   other ended first -> other is a prefix of self -> self >
        #   both ended        -> identical -> not <
        return i == n and j < m

    def __eq__(self, other: Suffix | str) -> bool:
        i = self.pos
        t = self.text
        n = len(t)
        if isinstance(other, Suffix):
            j, ot, m = other.pos, other.text, len(other.text)
        else:
            j, ot, m = 0, other, len(other)
        while i < n and j < m:
            if t[i] != ot[j]:
                return False
            i += 1
            j += 1
        return i == n and j == m  # equal only if BOTH ran out

    def __repr__(self):
        return f"Suffix({self.pos})"


class SuffixIndex:
    """All suffixes of `text`, sorted, inside a SkiplistSSet."""

    def __init__(self, text: str):
        self.text = text
        self.sset = SkiplistSSet()
        for i in range(len(text)):
            self.sset.add(Suffix(i, text))

    def __len__(self) -> int:
        return len(self.text)

    def search(self, query: str) -> list[int]:
        """Positions of every occurrence of query, in text order."""
        if not query:
            return []
        hits = []
        node = self._first_node_ge(query)
        while node is not None and self._starts_with(node.x.pos, query):
            hits.append(node.x.pos)
            node = node.next[0]  # step along level 0
        hits.sort()  # suffix order -> text order
        return hits

    # ---- internals ------------------------------------------------

    def _first_node_ge(self, query: str):
        """First node whose suffix is >= query, or None."""
        pred = self.sset._find_pred_node(query)
        return pred.next[0]  # successor of predecessor

    def _starts_with(self, pos: int, query: str) -> bool:
        t = self.text
        if len(t) - pos < len(query):
            return False
        return t[pos : pos + len(query)] == query
