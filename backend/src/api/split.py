"""Money maths. All amounts are integer sen; never floats."""

from collections.abc import Hashable, Sequence


def equal_split[K: Hashable](amount: int, participants: Sequence[K]) -> dict[K, int]:
    """Split `amount` sen equally. Leftover sen go one each to the first participants."""
    n = len(participants)
    if n == 0:
        raise ValueError("need at least one participant")
    if len(set(participants)) != n:
        raise ValueError("participants must be unique")
    base, leftover = divmod(amount, n)
    return {p: base + (1 if i < leftover else 0) for i, p in enumerate(participants)}


def suggest_transfers(nets: dict[int, int]) -> list[tuple[int, int, int]]:
    """Greedy (from, to, amount) transfers that settle the given nets.

    Positive net = is owed money. Nets must sum to zero.
    """
    if sum(nets.values()) != 0:
        raise ValueError("nets must sum to zero")
    debtors = sorted(([m, -n] for m, n in nets.items() if n < 0), key=lambda x: (-x[1], x[0]))
    creditors = sorted(([m, n] for m, n in nets.items() if n > 0), key=lambda x: (-x[1], x[0]))
    transfers: list[tuple[int, int, int]] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i][1], creditors[j][1])
        transfers.append((debtors[i][0], creditors[j][0], amount))
        debtors[i][1] -= amount
        creditors[j][1] -= amount
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return transfers
