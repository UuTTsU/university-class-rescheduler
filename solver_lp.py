from __future__ import annotations

from typing import Any

import pulp

from parser import slots_overlap_same_day


def _score_combination(
    slot_indices: list[int],
    all_slots: list[tuple],
    conflict_matrix: dict[str, list[bool]],
) -> dict[str, Any]:
    student_names = list(conflict_matrix.keys())
    per_student: dict[str, bool] = {}

    for name in student_names:
        conflicts = conflict_matrix[name]
        can_attend_all = all(not conflicts[i] for i in slot_indices)
        per_student[name] = can_attend_all

    students_attending_all = sum(1 for v in per_student.values() if v)
    chosen_slots = [all_slots[i] for i in slot_indices]

    return {
        "chosen_slots": chosen_slots,
        "students_attending_all": students_attending_all,
        "total_students": len(student_names),
        "per_student": per_student,
    }


def solve_lp(
    week1_slots: list[tuple],
    week2_slots: list[tuple],
    conflict_matrix: dict[str, list[bool]],
) -> dict[str, Any]:
    """Find the optimal 4-slot schedule via integer linear programming."""
    all_slots = week1_slots + week2_slots
    n_slots = len(all_slots)
    week1_indices = list(range(len(week1_slots)))
    week2_indices = list(range(len(week1_slots), n_slots))
    student_names = list(conflict_matrix.keys())

    if n_slots == 0:
        raise ValueError("No candidate slots available")

    prob = pulp.LpProblem("ClassScheduler", pulp.LpMaximize)
    x = pulp.LpVariable.dicts("slot", range(n_slots), cat=pulp.LpBinary)
    attend = pulp.LpVariable.dicts("attend", range(len(student_names)), cat=pulp.LpBinary)

    prob += pulp.lpSum(attend[i] for i in range(len(student_names)))

    prob += pulp.lpSum(x[s] for s in week1_indices) == 2, "week1_count"
    prob += pulp.lpSum(x[s] for s in week2_indices) == 2, "week2_count"

    for i in range(n_slots):
        for j in range(i + 1, n_slots):
            if slots_overlap_same_day(all_slots[i], all_slots[j]):
                prob += x[i] + x[j] <= 1, f"no_overlap_{i}_{j}"

    for si, name in enumerate(student_names):
        conflicts = conflict_matrix[name]
        for slot_idx in range(n_slots):
            prob += (
                attend[si] <= 2 - int(conflicts[slot_idx]) - x[slot_idx],
                f"attend_{si}_{slot_idx}",
            )

    solver = pulp.PULP_CBC_CMD(msg=False)
    status = prob.solve(solver)

    if pulp.LpStatus[status] != "Optimal":
        raise ValueError(f"LP solver did not find an optimal solution ({pulp.LpStatus[status]})")

    chosen_indices = [s for s in range(n_slots) if pulp.value(x[s]) == 1]
    if len(chosen_indices) != 4:
        raise ValueError("LP solver returned an unexpected number of chosen slots")

    return _score_combination(chosen_indices, all_slots, conflict_matrix)
