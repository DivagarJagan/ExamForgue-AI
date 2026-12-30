import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database import get_db_connection
from app.services.text_utils import (
    calculate_effective_marks,
    cosine_similarity,
    grounding_overlap,
    jaccard_similarity,
)

BLOOM_LEVELS = ["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"]


def validate_paper_in_db(
    paper_id: str,
    blueprint_id: Optional[str] = None,
    check_duplicates: bool = True,
    check_bloom_alignment: bool = True,
    check_mark_sum: bool = True,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    report_id = f"rep-{uuid.uuid4().hex[:10]}"

    with get_db_connection() as conn:
        paper_row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not paper_row:
            raise ValueError(f"Paper '{paper_id}' not found.")

        target_bp_id = blueprint_id or paper_row["blueprint_id"]
        bp_row = conn.execute(
            "SELECT id, total_marks, spec_json FROM blueprints WHERE id = ?",
            (target_bp_id,),
        ).fetchone()
        bp_spec = json.loads(bp_row["spec_json"]) if (bp_row and bp_row["spec_json"]) else None

        q_rows = conn.execute(
            "SELECT * FROM paper_questions WHERE paper_id = ? ORDER BY order_index ASC",
            (paper_id,),
        ).fetchall()
        questions = [dict(r) for r in q_rows]

        # Preload referenced chunks for grounding verification
        chunk_ids = [q["source_chunk_id"] for q in questions if q["source_chunk_id"]]
        chunk_map: Dict[str, str] = {}
        if chunk_ids:
            placeholders = ",".join("?" for _ in chunk_ids)
            c_rows = conn.execute(
                f"SELECT id, content FROM document_chunks WHERE id IN ({placeholders})",
                chunk_ids,
            ).fetchall()
            chunk_map = {r["id"]: r["content"] for r in c_rows}

        issues_by_q: Dict[str, List[Dict[str, str]]] = {q["id"]: [] for q in questions}
        checks: List[Dict[str, Any]] = []
        duplicate_pairs: List[Dict[str, Any]] = []

        # 1. Mark sum reconciliation (counts either/or pairs once)
        actual_marks = calculate_effective_marks(questions)
        expected_marks = int(bp_row["total_marks"]) if bp_row else int(paper_row["total_marks"])
        if check_mark_sum:
            marks_ok = actual_marks == expected_marks
            checks.append(
                {
                    "id": "val-marks",
                    "label": "Mark total integrity",
                    "passed": marks_ok,
                    "severity": "error",
                    "detail": (
                        f"Question marks sum to {actual_marks}/{expected_marks}."
                        if marks_ok
                        else f"Question marks sum to {actual_marks}, expected {expected_marks} (delta {actual_marks - expected_marks:+d})."
                    ),
                }
            )

        # 2. Duplicate / near-duplicate detection
        if check_duplicates:
            for i in range(len(questions)):
                for j in range(i + 1, len(questions)):
                    qa, qb = questions[i], questions[j]
                    jac = jaccard_similarity(qa["prompt"], qb["prompt"])
                    cos = cosine_similarity(qa["prompt"], qb["prompt"])
                    combined = round(max(jac, cos), 2)
                    if combined >= 0.72:
                        duplicate_pairs.append(
                            {
                                "question_a_id": qa["id"],
                                "question_a_number": qa["number"],
                                "question_b_id": qb["id"],
                                "question_b_number": qb["number"],
                                "similarity": combined,
                            }
                        )
                        issues_by_q[qb["id"]].append(
                            {
                                "id": f"iss-dup-{qa['number']}-{qb['number']}",
                                "severity": "warning",
                                "code": "NEAR_DUPLICATE",
                                "message": f"Similarity {int(combined * 100)}% with Question {qa['number']}.",
                                "suggestion": "Replace with a distinct concept or ask from a higher Bloom level.",
                            }
                        )
            checks.append(
                {
                    "id": "val-duplicates",
                    "label": "Duplicate question detection",
                    "passed": len(duplicate_pairs) == 0,
                    "severity": "warning",
                    "detail": (
                        "No near-duplicate question stems detected (threshold 72%)."
                        if not duplicate_pairs
                        else f"Detected {len(duplicate_pairs)} near-duplicate pair(s) above 72% similarity."
                    ),
                }
            )

        # 3. Source grounding audit
        low_grounding_count = 0
        grounding_scores: List[float] = []
        for q in questions:
            chunk_text = chunk_map.get(q["source_chunk_id"] or "")
            if chunk_text:
                raw_overlap = grounding_overlap(f"{q['prompt']} {q['answer_summary']}", chunk_text)
                # Blend stored score with live lexical verification
                recomputed = round(max(float(q["grounding_score"]), min(0.98, 0.45 + 0.55 * raw_overlap)), 2)
            else:
                recomputed = float(q["grounding_score"])
            grounding_scores.append(recomputed)

            if recomputed < 0.75:
                low_grounding_count += 1
                issues_by_q[q["id"]].append(
                    {
                        "id": f"iss-grd-{q['number']}",
                        "severity": "warning",
                        "code": "LOW_GROUNDING",
                        "message": f"Grounding score ({int(recomputed * 100)}%) falls below the 75% verification threshold.",
                        "suggestion": "Link this question to an indexed syllabus chunk or revise its stem.",
                    }
                )

        mean_grounding = round(sum(grounding_scores) / len(grounding_scores), 2) if grounding_scores else 0.0
        checks.append(
            {
                "id": "val-grounding",
                "label": "Source grounding verification",
                "passed": mean_grounding >= 0.80 and low_grounding_count == 0,
                "severity": "warning",
                "detail": (
                    f"Mean grounding score is {int(mean_grounding * 100)}% with {low_grounding_count} flagged item(s)."
                ),
            }
        )

        # 4. Bloom distribution & topic coverage
        bloom_actual_marks = {level: 0 for level in BLOOM_LEVELS}
        topic_actual_marks: Dict[str, int] = {}
        for q in questions:
            level = q["bloom_level"] if q["bloom_level"] in bloom_actual_marks else "Understand"
            bloom_actual_marks[level] += int(q["marks"])
            topic_actual_marks[q["topic"]] = topic_actual_marks.get(q["topic"], 0) + int(q["marks"])

        if check_bloom_alignment and bp_spec and actual_marks > 0:
            target_bloom = bp_spec.get("bloomTargetPercent", {})
            max_drift = max(
                abs((bloom_actual_marks[lvl] / actual_marks) * 100 - float(target_bloom.get(lvl, 0)))
                for lvl in BLOOM_LEVELS
            )
            checks.append(
                {
                    "id": "val-bloom",
                    "label": "Bloom taxonomy alignment",
                    "passed": max_drift <= 20,
                    "severity": "info",
                    "detail": (
                        f"Maximum cognitive band deviation from blueprint is {max_drift:.1f} percentage points."
                    ),
                }
            )

        # Update question statuses & issues inside SQLite
        flagged_count = 0
        for q in questions:
            q_issues = issues_by_q[q["id"]]
            status = "flagged" if q_issues else ("edited" if q["status"] == "edited" else "verified")
            if status == "flagged":
                flagged_count += 1
            conn.execute(
                "UPDATE paper_questions SET status = ?, issues_json = ? WHERE id = ?",
                (status, json.dumps(q_issues), q["id"]),
            )

        # Compute overall score (0–100)
        mark_factor = 100.0 if actual_marks == expected_marks else max(55.0, 100.0 - abs(actual_marks - expected_marks))
        dup_penalty = len(duplicate_pairs) * 8.0
        flag_penalty = low_grounding_count * 6.0
        overall_score = round(max(0.0, min(100.0, 0.5 * (mean_grounding * 100) + 0.5 * mark_factor - dup_penalty - flag_penalty)), 1)
        overall_passed = all(c["passed"] for c in checks if c["severity"] == "error") and flagged_count == 0

        conn.execute(
            """
            INSERT INTO validation_reports (
                id, paper_id, blueprint_id, passed, overall_score, flagged_count,
                duplicate_pairs_json, checks_json, bloom_actual_json, topic_actual_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report_id,
                paper_id,
                target_bp_id,
                1 if overall_passed else 0,
                overall_score,
                flagged_count,
                json.dumps(duplicate_pairs),
                json.dumps(checks),
                json.dumps(bloom_actual_marks),
                json.dumps(topic_actual_marks),
                now,
            ),
        )
        conn.commit()

    return {
        "id": report_id,
        "paper_id": paper_id,
        "blueprint_id": target_bp_id,
        "passed": overall_passed,
        "overall_score": overall_score,
        "mean_grounding": mean_grounding,
        "flagged_count": flagged_count,
        "duplicate_pairs": duplicate_pairs,
        "checks": checks,
        "bloom_actual_marks": bloom_actual_marks,
        "topic_actual_marks": topic_actual_marks,
        "created_at": now,
    }
