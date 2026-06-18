from __future__ import annotations

from itertools import combinations
from typing import Any

from parser import slots_overlap_same_day
from solver_lp import _score_combination


def _valid_pairs(slots: list[tuple]) -> list[tuple[int, int]]:
    """All same-week slot pairs that do not overlap on the same day."""
    pairs: list[tuple[int, int]] = []
    n = len(slots)
    for i, j in combinations(range(n), 2):
        if not slots_overlap_same_day(slots[i], slots[j]):
            pairs.append((i, j))
    return pairs


def _score_pair(
    pair: tuple[int, int],
    week_offset: int,
    conflict_matrix: dict[str, list[bool]],
) -> int:
    """Count students who can attend both slots in a week pair."""
    i, j = pair
    global_i = week_offset + i
    global_j = week_offset + j
    count = 0
    for conflicts in conflict_matrix.values():
        if not conflicts[global_i] and not conflicts[global_j]:
            count += 1
    return count


def solve_csp_top5(
    week1_slots: list[tuple],
    week2_slots: list[tuple],
    conflict_matrix: dict[str, list[bool]],
    top_n_pairs: int = 50,
) -> list[dict[str, Any]]:
    """Return the top 5 four-slot schedules via pruned enumeration."""
    all_slots = week1_slots + week2_slots
    week2_offset = len(week1_slots)

    week1_pairs = _valid_pairs(week1_slots)
    week2_pairs = _valid_pairs(week2_slots)

    week1_pairs.sort(
        key=lambda p: _score_pair(p, 0, conflict_matrix),
        reverse=True,
    )
    week2_pairs.sort(
        key=lambda p: _score_pair(p, week2_offset, conflict_matrix),
        reverse=True,
    )

    top_week1 = week1_pairs[:top_n_pairs]
    top_week2 = week2_pairs[:top_n_pairs]

    results: list[dict[str, Any]] = []

    for w1_i, w1_j in top_week1:
        for w2_i, w2_j in top_week2:
            indices = [
                w1_i,
                w1_j,
                week2_offset + w2_i,
                week2_offset + w2_j,
            ]
            result = _score_combination(indices, all_slots, conflict_matrix)
            results.append(result)

    results.sort(key=lambda r: r["students_attending_all"], reverse=True)

    seen: set[tuple] = set()
    unique: list[dict[str, Any]] = []
    for result in results:
        key = tuple(
            (s[0].isoformat(), s[1].isoformat()) for s in result["chosen_slots"]
        )
        if key not in seen:
            seen.add(key)
            unique.append(result)
        if len(unique) >= 5:
            break

    return unique
