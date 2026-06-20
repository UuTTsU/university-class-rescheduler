from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from dateutil import parser as date_parser
from openpyxl import load_workbook

PERIOD_START = datetime(2026, 6, 22)
PERIOD_END = datetime(2026, 7, 5, 23, 59, 59)
CLASS_DURATION = timedelta(hours=3)
EXAM_DURATION = timedelta(hours=1, minutes=30)

WEEK1_START = datetime(2026, 6, 22)
WEEK1_END = datetime(2026, 6, 28, 23, 59, 59)
WEEK2_START = datetime(2026, 6, 29)
WEEK2_END = datetime(2026, 7, 5, 23, 59, 59)

DAY_START_HOUR = 9
DAY_END_HOUR = 21  # latest class end time
SLOT_INCREMENT_MINUTES = 30


def parse_date(raw_date: Any, raw_time: Any) -> datetime:
    """Parse date/time from Excel cells into a timezone-naive datetime."""
    if raw_date is None or (isinstance(raw_date, str) and not raw_date.strip()):
        raise ValueError("Missing exam date")

    if isinstance(raw_date, datetime):
        parsed_date = raw_date.date()
    else:
        date_str = str(raw_date).strip()
        if not date_str:
            raise ValueError("Missing exam date")

        if "." in date_str and "/" not in date_str:
            parsed_date = date_parser.parse(date_str, dayfirst=True).date()
        elif "/" in date_str:
            parsed_date = date_parser.parse(date_str, dayfirst=False).date()
        else:
            parsed_date = date_parser.parse(date_str, dayfirst=True).date()

    if raw_time is None or (isinstance(raw_time, str) and not str(raw_time).strip()):
        raise ValueError(f"Missing exam time for date {raw_date}")

    if isinstance(raw_time, datetime):
        parsed_time = raw_time.time()
    else:
        time_str = str(raw_time).strip()
        parsed_time = date_parser.parse(time_str).time()

    return datetime.combine(parsed_date, parsed_time)


def _is_header_row(row: tuple) -> bool:
    """Detect title/header rows that should be skipped."""
    if not row or len(row) < 4:
        return True

    first = str(row[0]).strip().lower() if row[0] is not None else ""
    date_cell = str(row[2]).strip().lower() if row[2] is not None else ""

    if first in ("student", "student name", "name"):
        return True
    if date_cell in ("date", ""):
        return True
    if row[2] is None:
        return True

    return False


def _validate_period(dt: datetime, context: str) -> str | None:
    if dt < PERIOD_START or dt > PERIOD_END:
        return (
            f"{context} ({dt.strftime('%Y-%m-%d %H:%M')}) is outside "
            f"Jun 22 – Jul 5, 2026 and was skipped"
        )
    return None


def load_exam_schedule(
    filepath: str,
) -> tuple[dict[str, list[tuple[datetime, datetime]]], list[str]]:
    """Read xlsx (no header) and return (schedule, warnings)."""
    wb = load_workbook(filepath, read_only=True, data_only=True)
    ws = wb.active
    if ws is None:
        wb.close()
        raise ValueError("Workbook has no active sheet")

    schedule: dict[str, list[tuple[datetime, datetime]]] = {}
    warnings: list[str] = []
    row_count = 0

    for row in ws.iter_rows(min_row=1, values_only=True):
        if not row or all(cell is None or str(cell).strip() == "" for cell in row):
            continue

        if _is_header_row(row):
            continue

        if len(row) < 4:
            continue

        student_name = str(row[0]).strip()
        if not student_name:
            continue

        try:
            exam_start = parse_date(row[2], row[3])
        except ValueError:
            continue
        warning = _validate_period(exam_start, f"Exam for {student_name}")
        if warning:
            warnings.append(warning)
            row_count += 1
            continue
        exam_end = exam_start + EXAM_DURATION

        schedule.setdefault(student_name, []).append((exam_start, exam_end))
        row_count += 1

    wb.close()

    if not schedule:
        raise ValueError("No valid exam rows found in the uploaded file")

    return schedule, warnings


def generate_candidate_slots(week: int) -> list[tuple[datetime, datetime]]:
    """Generate 30-minute start slots for week 1 (Jun 22–28) or week 2 (Jun 29–Jul 5)."""
    if week == 1:
        start_day, end_day = WEEK1_START, WEEK1_END
    elif week == 2:
        start_day, end_day = WEEK2_START, WEEK2_END
    else:
        raise ValueError("week must be 1 or 2")

    slots: list[tuple[datetime, datetime]] = []
    current_day = start_day.date()
    last_day = end_day.date()

    while current_day <= last_day:
        slot_start = datetime.combine(current_day, datetime.min.time()).replace(
            hour=DAY_START_HOUR, minute=0
        )
        latest_start = datetime.combine(current_day, datetime.min.time()).replace(
            hour=DAY_END_HOUR - 3, minute=0
        )

        while slot_start <= latest_start:
            slot_end = slot_start + CLASS_DURATION
            slots.append((slot_start, slot_end))
            slot_start += timedelta(minutes=SLOT_INCREMENT_MINUTES)

        current_day += timedelta(days=1)

    return slots


def windows_overlap(
    start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime
) -> bool:
    return start_a < end_b and start_b < end_a


def build_conflict_matrix(
    students: dict[str, list[tuple[datetime, datetime]]],
    slots: list[tuple[datetime, datetime]],
) -> dict[str, list[bool]]:
    """Return {student: [True if conflict in slot, ...]} for each candidate slot."""
    matrix: dict[str, list[bool]] = {}

    for student_name, exams in students.items():
        conflicts: list[bool] = []
        for slot_start, slot_end in slots:
            has_conflict = any(
                windows_overlap(slot_start, slot_end, exam_start, exam_end)
                for exam_start, exam_end in exams
            )
            conflicts.append(has_conflict)
        matrix[student_name] = conflicts

    return matrix


def slots_overlap_same_day(
    slot_a: tuple[datetime, datetime], slot_b: tuple[datetime, datetime]
) -> bool:
    """True if two class slots are on the same day and their windows overlap."""
    start_a, end_a = slot_a
    start_b, end_b = slot_b
    if start_a.date() != start_b.date():
        return False
    return windows_overlap(start_a, end_a, start_b, end_b)


def slots_same_day(
    slot_a: tuple[datetime, datetime], slot_b: tuple[datetime, datetime]
) -> bool:
    """True if two class slots fall on the same calendar day."""
    return slot_a[0].date() == slot_b[0].date()
