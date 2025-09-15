from __future__ import annotations

from dataclasses import dataclass
from typing import Generator, Iterable, List, Sequence, Tuple


@dataclass
class Fold:
    fold_id: int
    test_blocks: Tuple[int, ...]
    train_idx: List[int]
    test_idx: List[int]


def _blocks(n: int, k: int) -> List[List[int]]:
    """Split range(n) into k contiguous blocks with sizes differing by at most 1."""
    if n <= 0 or k <= 0:
        return []
    base = n // k
    rem = n % k
    blocks: List[List[int]] = []
    start = 0
    for i in range(k):
        sz = base + (1 if i < rem else 0)
        end = start + sz
        blocks.append(list(range(start, end)))
        start = end
    return blocks


def _block_bounds(block: Sequence[int]) -> Tuple[int, int]:
    if not block:
        return -1, -1
    return int(block[0]), int(block[-1])


def _apply_purge_embargo(
    n: int,
    test_blocks: Iterable[Sequence[int]],
    purge: int,
    embargo: int,
) -> List[bool]:
    """Return a Boolean mask of length n indicating allowable training indices.

    Any index that lies within a test block, within `purge` bars before a test block,
    or within `embargo` bars after a test block is disallowed.
    """
    allow = [True] * n
    for tb in test_blocks:
        if not tb:
            continue
        s, e = _block_bounds(tb)
        # Disallow the test region itself
        for i in range(s, e + 1):
            if 0 <= i < n:
                allow[i] = False
        # Purge before and embargo after
        purge_start = max(0, s - max(0, int(purge)))
        embargo_end = min(n - 1, e + max(0, int(embargo)))
        for i in range(purge_start, s):
            allow[i] = False
        for i in range(e + 1, embargo_end + 1):
            allow[i] = False
    return allow


def cpcv_splits(
    n: int,
    k: int,
    *,
    purge: int = 0,
    embargo: int = 0,
    n_test_blocks: int = 1,
) -> Generator[Fold, None, None]:
    """Yield CPCV folds over n samples split into k contiguous blocks.

    - When `n_test_blocks=1`, this reduces to a purged K-fold iterator, where each
      fold holds out one contiguous test block.
    - Purge and embargo operate in units of bars (indices) around the union of
      test blocks for a given fold.
    """
    if n <= 0 or k <= 0:
        return
    blocks = _blocks(n, k)
    # Enumerate test block selections
    from itertools import combinations

    fold_id = 0
    for combo in combinations(range(k), r=max(1, int(n_test_blocks))):
        test_blocks = [blocks[i] for i in combo]
        allow = _apply_purge_embargo(n, test_blocks, purge, embargo)
        test_idx: List[int] = []
        for b in test_blocks:
            test_idx.extend(list(b))
        train_idx = [i for i in range(n) if allow[i] and i not in test_idx]
        yield Fold(
            fold_id=fold_id,
            test_blocks=tuple(combo),
            train_idx=train_idx,
            test_idx=test_idx,
        )
        fold_id += 1


__all__ = [
    "Fold",
    "cpcv_splits",
]

