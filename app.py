from __future__ import annotations

import os
import uuid
from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from parser import build_conflict_matrix, generate_candidate_slots, load_exam_schedule
from solver_csp import solve_csp_top5
from solver_lp import solve_lp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"xlsx"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _format_slot(slot: tuple[datetime, datetime]) -> dict:
    start, end = slot
    return {
        "date": start.strftime("%Y-%m-%d"),
        "day": start.strftime("%A"),
        "start": start.strftime("%H:%M"),
        "end": end.strftime("%H:%M"),
        "start_dt": start,
        "end_dt": end,
    }


def _slot_attendance(
    slot_index: int,
    all_slots: list[tuple],
    conflict_matrix: dict[str, list[bool]],
) -> int:
    count = 0
    for conflicts in conflict_matrix.values():
        if not conflicts[slot_index]:
            count += 1
    return count


def _enrich_result(
    result: dict,
    all_slots: list[tuple],
    conflict_matrix: dict[str, list[bool]],
) -> dict:
    slot_details = []
    for slot in result["chosen_slots"]:
        slot_index = all_slots.index(slot)
        formatted = _format_slot(slot)
        formatted["attendance"] = _slot_attendance(slot_index, all_slots, conflict_matrix)
        slot_details.append(formatted)

    student_breakdown = []
    for name, can_attend in result["per_student"].items():
        conflicts = conflict_matrix[name]
        conflict_slots = []
        for idx, chosen in enumerate(result["chosen_slots"]):
            slot_idx = all_slots.index(chosen)
            if conflicts[slot_idx]:
                conflict_slots.append(idx + 1)
        student_breakdown.append(
            {
                "name": name,
                "can_attend_all": can_attend,
                "conflict_slots": conflict_slots,
            }
        )

    return {
        **result,
        "slot_details": slot_details,
        "student_breakdown": student_breakdown,
    }


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        flash("No file selected. Please choose an .xlsx file.")
        return redirect(url_for("index"))

    file = request.files["file"]
    if not file or file.filename == "":
        flash("No file selected. Please choose an .xlsx file.")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash("Invalid file type. Please upload an .xlsx file.")
        return redirect(url_for("index"))

    filename = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    filepath = os.path.join(UPLOAD_FOLDER, unique_name)

    try:
        file.save(filepath)

        students, parse_warnings = load_exam_schedule(filepath)
        for warning in parse_warnings:
            flash(warning)
        week1_slots = generate_candidate_slots(1)
        week2_slots = generate_candidate_slots(2)
        all_slots = week1_slots + week2_slots

        if not all_slots:
            flash("No valid candidate slots could be generated.")
            return redirect(url_for("index"))

        conflict_matrix = build_conflict_matrix(students, all_slots)

        lp_result = solve_lp(week1_slots, week2_slots, conflict_matrix)
        csp_results = solve_csp_top5(week1_slots, week2_slots, conflict_matrix)

        lp_enriched = _enrich_result(lp_result, all_slots, conflict_matrix)
        csp_enriched = [
            _enrich_result(r, all_slots, conflict_matrix) for r in csp_results
        ]

        return render_template(
            "results.html",
            lp_result=lp_enriched,
            csp_results=csp_enriched,
            total_students=lp_result["total_students"],
        )

    except ValueError as exc:
        flash(str(exc))
        return redirect(url_for("index"))
    except Exception:
        flash("Could not read the uploaded file. Please check the format and try again.")
        return redirect(url_for("index"))
    finally:
        if os.path.exists(filepath):
            os.remove(filepath)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
