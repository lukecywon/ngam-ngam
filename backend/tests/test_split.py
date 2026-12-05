import pytest

from api.split import equal_split, suggest_transfers


def test_even_split():
    assert equal_split(900, ["a", "b", "c"]) == {"a": 300, "b": 300, "c": 300}


def test_leftover_goes_to_first_in_order():
    assert equal_split(10000, ["c", "a", "b"]) == {"c": 3334, "a": 3333, "b": 3333}
    assert equal_split(1001, [1, 2, 3]) == {1: 334, 2: 334, 3: 333}


@pytest.mark.parametrize("amount", [1, 2, 7, 99, 100, 12345, 999_999])
@pytest.mark.parametrize("n", [1, 2, 3, 4, 7])
def test_shares_sum_to_total(amount, n):
    shares = equal_split(amount, list(range(n)))
    assert sum(shares.values()) == amount
    assert max(shares.values()) - min(shares.values()) <= 1
    assert all(isinstance(v, int) for v in shares.values())


def test_amount_smaller_than_participants():
    assert equal_split(2, [1, 2, 3]) == {1: 1, 2: 1, 3: 0}


def test_rejects_empty_and_duplicates():
    with pytest.raises(ValueError):
        equal_split(100, [])
    with pytest.raises(ValueError):
        equal_split(100, [1, 1])


def test_transfers_settle_nets():
    nets = {1: 5000, 2: -3000, 3: -2500, 4: 500}
    transfers = suggest_transfers(nets)
    after = dict(nets)
    for f, t, a in transfers:
        assert a > 0
        after[f] += a
        after[t] -= a
    assert all(v == 0 for v in after.values())


def test_transfers_none_when_settled():
    assert suggest_transfers({1: 0, 2: 0}) == []


def test_transfers_reject_unbalanced():
    with pytest.raises(ValueError):
        suggest_transfers({1: 1, 2: 0})
