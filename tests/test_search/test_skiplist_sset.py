import random

import pytest

from textual_suffix_search.search.sset import SkiplistSSet


@pytest.fixture(params=[SkiplistSSet], ids=lambda c: c.__name__)
def sl(request):
    return request.param()


def contents(s):
    return s.to_list()


class TestConstruction:
    def test_new_set_is_empty(self, sl):
        assert sl.size == 0
        assert len(sl) == 0
        assert sl.is_empty()
        assert contents(sl) == []

    def test_add_single_element(self, sl):
        assert sl.add(5) is True

        assert sl.size == 1
        assert not sl.is_empty()
        assert contents(sl) == [5]

    def test_add_keeps_sorted_order(self, sl):
        for v in [5, 3, 7, 1, 9]:
            sl.add(v)

        assert contents(sl) == [1, 3, 5, 7, 9]

    def test_add_duplicate_returns_false(self, sl):
        assert sl.add(5) is True
        assert sl.add(5) is False

        assert sl.size == 1
        assert contents(sl) == [5]

    def test_duplicates_do_not_change_contents(self, sl):
        values = [5, 3, 5, 1, 3, 7, 1]

        for v in values:
            sl.add(v)

        assert contents(sl) == [1, 3, 5, 7]


class TestFind:
    def test_find_on_empty_returns_none(self, sl):
        assert sl.find(10) is None

    def test_find_existing_values(self, sl):
        for v in [1, 3, 5, 7, 9]:
            sl.add(v)

        assert sl.find(1) == 1
        assert sl.find(5) == 5
        assert sl.find(9) == 9

    def test_find_returns_successor(self, sl):
        for v in [1, 3, 5, 7, 9]:
            sl.add(v)

        assert sl.find(0) == 1
        assert sl.find(2) == 3
        assert sl.find(4) == 5
        assert sl.find(8) == 9

    def test_find_returns_none_when_no_successor_exists(self, sl):
        for v in [1, 3, 5]:
            sl.add(v)

        assert sl.find(10) is None

    def test_find_smallest_successor(self, sl):
        for v in [10, 20, 30, 40]:
            sl.add(v)

        assert sl.find(11) == 20
        assert sl.find(21) == 30
        assert sl.find(31) == 40


class TestContains:
    def test_contains_existing(self, sl):
        sl.add(42)

        assert 42 in sl

    def test_contains_missing(self, sl):
        sl.add(42)

        assert 99 not in sl


class TestRemove:
    def test_size_decrements_on_remove(self, sl):
        sl.add(1)
        sl.remove(1)
        assert sl.size == 0

    def test_remove_existing_value(self, sl):
        for v in [1, 3, 5, 7, 9]:
            sl.add(v)

        assert sl.remove(5) is True

        assert contents(sl) == [1, 3, 7, 9]
        assert 5 not in sl

    def test_remove_missing_value_returns_false(self, sl):
        for v in [1, 3, 5]:
            sl.add(v)

        assert sl.remove(10) is False

        assert contents(sl) == [1, 3, 5]

    def test_remove_smallest_value(self, sl):
        for v in [1, 3, 5]:
            sl.add(v)

        assert sl.remove(1) is True

        assert contents(sl) == [3, 5]

    def test_remove_largest_value(self, sl):
        for v in [1, 3, 5]:
            sl.add(v)

        assert sl.remove(5) is True

        assert contents(sl) == [1, 3]

    def test_remove_until_empty(self, sl):
        for v in [1, 2, 3, 4, 5]:
            sl.add(v)

        for v in [1, 2, 3, 4, 5]:
            assert sl.remove(v) is True

        assert sl.size == 0
        assert sl.is_empty()
        assert contents(sl) == []

    def test_remove_same_value_twice(self, sl):
        sl.add(10)

        assert sl.remove(10) is True
        assert sl.remove(10) is False


class TestSize:
    @pytest.mark.parametrize(
        "values",
        [
            [],
            [1],
            [1, 2],
            [5, 3, 7, 1, 9],
            list(range(20)),
        ],
    )
    def test_size_matches_unique_elements(self, sl, values):
        for v in values:
            sl.add(v)

        assert sl.size == len(set(values))

    def test_duplicate_add_does_not_change_size(self, sl):
        sl.add(123)

        before = sl.size

        sl.add(123)

        assert sl.size == before


class TestMixedOps:
    def test_add_remove_add(self, sl):
        sl.add(10)
        sl.add(20)

        sl.remove(10)

        sl.add(15)

        assert contents(sl) == [15, 20]

    def test_find_after_removal(self, sl):
        for v in [10, 20, 30]:
            sl.add(v)

        sl.remove(20)

        assert sl.find(20) == 30

    def test_repeated_add_remove_cycles(self, sl):
        for _ in range(5):
            for i in range(100):
                assert sl.add(i) is True

            assert sl.size == 100

            for i in range(100):
                assert sl.remove(i) is True

            assert sl.size == 0
            assert sl.is_empty()


class TestRandomizedBehaviour:
    def test_random_insertions_match_python_set(self, sl):
        reference = set()

        values = list(range(100))
        random.shuffle(values)

        for v in values:
            sl.add(v)
            reference.add(v)

        assert contents(sl) == sorted(reference)
        assert sl.size == len(reference)

    def test_random_insertions_and_removals_match_python_set(self, sl):
        reference = set()

        values = list(range(100))

        for v in values:
            sl.add(v)
            reference.add(v)

        random.shuffle(values)

        for v in values[:50]:
            assert sl.remove(v) is True
            reference.remove(v)

        assert contents(sl) == sorted(reference)
        assert sl.size == len(reference)

    def test_random_operations_match_reference_model(self, sl):
        rng = random.Random(20261119)
        reference = set()

        for _ in range(1000):
            value = rng.randint(0, 100)
            op = rng.random()

            if op < 0.50:
                expected = value not in reference

                assert sl.add(value) is expected

                reference.add(value)

            elif op < 0.75:
                expected = value in reference

                assert sl.remove(value) is expected

                reference.discard(value)

            else:
                expected = min(
                    (x for x in reference if x >= value),
                    default=None,
                )

                assert sl.find(value) == expected

        assert contents(sl) == sorted(reference)
        assert sl.size == len(reference)


class TestheightHandling:
    def test_height_growth_does_not_break_structure(self, sl, monkeypatch):
        heights = iter([4, 3, 2, 1, 0])

        def fake_height():
            return next(heights)

        monkeypatch.setattr(sl, "_pick_height", fake_height)

        for v in [10, 20, 30, 40, 50]:
            sl.add(v)

        assert sl.to_list() == [10, 20, 30, 40, 50]
        assert len(sl) == 5
