from io import BytesIO

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_stage3_complete():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["stage"] == "google-ai-rag-ready"
        assert body["database"]["connected"] is True
        assert body["database"]["schema_version"] == "4.0.0"
        assert body["database"]["chunk_records"] >= 1
        assert body["provider"]["active_provider"] in {"local_grounded_engine", "google_gemini"}
        assert all(ep["status"] == "implemented" for ep in body["endpoints"])


def test_document_upload_inspect_and_delete():
    sample_text = (
        "Virtual Memory Concepts\n\n"
        "Demand paging loads pages into physical frames only when referenced by a running process. "
        "Page faults trigger the operating system to locate the missing page on backing store, "
        "evict a victim frame using LRU or Clock replacement, and update the page table entry.\n\n"
        "Thrashing Prevention\n\n"
        "When the sum of active working sets exceeds available physical memory, the CPU spends "
        "excessive time swapping pages rather than executing instructions."
    ).encode("utf-8")

    with TestClient(app) as client:
        upload = client.post(
            "/api/v1/documents",
            files={"file": ("unit_test_vm.txt", BytesIO(sample_text), "text/plain")},
            data={"title": "Pytest VM Notes", "course_code": "CS-301"},
        )
        assert upload.status_code == 201, upload.text
        created = upload.json()
        doc_id = created["document"]["id"]
        assert created["document"]["is_synthetic"] is False
        assert created["chunk_count"] >= 1

        detail = client.get(f"/api/v1/documents/{doc_id}")
        assert detail.status_code == 200
        assert detail.json()["chunk_count"] == created["chunk_count"]

        deleted = client.delete(f"/api/v1/documents/{doc_id}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True


def test_full_generation_validation_repair_and_export_lifecycle():
    with TestClient(app) as client:
        # 1. Save blueprint
        bp_payload = {
            "title": "Pytest Stage 3 Complete Blueprint",
            "courseCode": "CS-301",
            "department": "Computer Science & Engineering",
            "semester": "Semester V",
            "durationMinutes": 90,
            "totalMarks": 24,
            "passingMarks": 10,
            "sections": [
                {
                    "id": "sec-a",
                    "label": "Section A",
                    "format": "MCQ",
                    "questionCount": 2,
                    "marksPerQuestion": 2,
                    "choicePolicy": "Compulsory",
                },
                {
                    "id": "sec-b",
                    "label": "Section B",
                    "format": "Short Answer",
                    "questionCount": 2,
                    "marksPerQuestion": 5,
                    "choicePolicy": "Compulsory",
                },
                {
                    "id": "sec-c",
                    "label": "Section C",
                    "format": "Long Answer",
                    "questionCount": 1,
                    "marksPerQuestion": 10,
                    "choicePolicy": "Compulsory",
                },
            ],
            "topicWeights": [
                {"id": "t-1", "topic": "CPU Scheduling", "unit": "Unit 2", "weightPercent": 50, "targetDifficulty": "Medium"},
                {"id": "t-2", "topic": "Virtual Memory & Paging", "unit": "Unit 3", "weightPercent": 50, "targetDifficulty": "Hard"},
            ],
            "bloomTargetPercent": {
                "Remember": 20,
                "Understand": 20,
                "Apply": 20,
                "Analyze": 20,
                "Evaluate": 10,
                "Create": 10,
            },
            "isSynthetic": False,
        }
        bp_res = client.post("/api/v1/blueprints", json=bp_payload)
        assert bp_res.status_code == 201, bp_res.text
        bp_id = bp_res.json()["id"]

        # 2. Generate grounded paper
        gen_res = client.post(
            "/api/v1/generation",
            json={"blueprint_id": bp_id, "source_document_ids": [], "strict_grounding": True},
        )
        assert gen_res.status_code == 201, gen_res.text
        gen = gen_res.json()
        assert gen["provider"] in {"local_grounded_engine", "google_gemini"}
        assert gen["question_count"] == 5
        assert gen["total_marks"] == 24
        paper_id = gen["paper_id"]

        paper = client.get(f"/api/v1/papers/{paper_id}").json()
        first_q_id = paper["questions"][0]["id"]

        # 3. Validate paper & inspect history
        val_res = client.post("/api/v1/validation", json={"paper_id": paper_id, "blueprint_id": bp_id})
        assert val_res.status_code == 201, val_res.text
        val_hist = client.get(f"/api/v1/validation/history/{paper_id}")
        assert val_hist.status_code == 200
        assert len(val_hist.json()) >= 1

        # 4. Suggest repair candidates & execute repair + auto re-validation
        sug_res = client.post(
            "/api/v1/repair/suggest",
            json={"paper_id": paper_id, "question_ids": [first_q_id]},
        )
        assert sug_res.status_code == 200, sug_res.text
        assert len(sug_res.json()["suggestions"][0]["candidates"]) >= 1

        rep_res = client.post(
            "/api/v1/repair",
            json={"paper_id": paper_id, "question_ids": [first_q_id], "issue_codes": ["BLOOM_DRIFT"]},
        )
        assert rep_res.status_code == 200, rep_res.text
        rep_body = rep_res.json()
        assert rep_body["repaired_count"] == 1
        assert rep_body["validation_report"] is not None

        rep_hist = client.get(f"/api/v1/repair/history/{paper_id}")
        assert rep_hist.status_code == 200
        assert len(rep_hist.json()) == 1

        # 5. Export all 4 formats (PDF, DOCX, JSON, CSV), verify download, and clean up
        created_exports = []
        for fmt in ("pdf", "docx", "json", "csv"):
            exp_res = client.post(
                "/api/v1/export",
                json={
                    "paper_id": paper_id,
                    "format": fmt,
                    "include_answer_key": True,
                    "include_blueprint_matrix": True,
                    "institution_header": "Pytest University",
                },
            )
            assert exp_res.status_code == 201, exp_res.text
            exp = exp_res.json()
            assert exp["size_bytes"] > 0
            created_exports.append(exp["id"])

            dl = client.get(exp["download_url"])
            assert dl.status_code == 200
            assert len(dl.content) == exp["size_bytes"]
            if fmt == "pdf":
                assert dl.content.startswith(b"%PDF")

        exp_list = client.get("/api/v1/export")
        assert exp_list.status_code == 200
        for eid in created_exports:
            del_res = client.delete(f"/api/v1/export/{eid}")
            assert del_res.status_code == 200


def test_either_or_internal_choice_generation_and_validation():
    with TestClient(app) as client:
        bp_payload = {
            "title": "Pytest Either-Or Blueprint",
            "courseCode": "CS-301",
            "department": "Computer Science & Engineering",
            "semester": "Semester V",
            "durationMinutes": 120,
            "totalMarks": 36,
            "passingMarks": 15,
            "sections": [
                {
                    "id": "sec-a",
                    "label": "Section A",
                    "format": "MCQ",
                    "questionCount": 2,
                    "marksPerQuestion": 2,
                    "choicePolicy": "Compulsory",
                },
                {
                    "id": "sec-b",
                    "label": "Section B",
                    "format": "Short Answer",
                    "questionCount": 2,
                    "marksPerQuestion": 6,
                    "choicePolicy": "Either/Or (a or b)",
                },
                {
                    "id": "sec-c",
                    "label": "Section C",
                    "format": "Long Answer",
                    "questionCount": 2,
                    "marksPerQuestion": 10,
                    "choicePolicy": "Either/Or (a or b)",
                },
            ],
            "topicWeights": [
                {"id": "t-1", "topic": "CPU Scheduling", "unit": "Unit 2", "weightPercent": 50, "targetDifficulty": "Medium"},
                {"id": "t-2", "topic": "Virtual Memory & Paging", "unit": "Unit 3", "weightPercent": 50, "targetDifficulty": "Hard"},
            ],
            "bloomTargetPercent": {
                "Remember": 15,
                "Understand": 20,
                "Apply": 25,
                "Analyze": 20,
                "Evaluate": 10,
                "Create": 10,
            },
            "isSynthetic": False,
        }
        bp_res = client.post("/api/v1/blueprints", json=bp_payload)
        assert bp_res.status_code == 201, bp_res.text
        bp_id = bp_res.json()["id"]

        gen_res = client.post(
            "/api/v1/generation",
            json={"blueprint_id": bp_id, "source_document_ids": [], "strict_grounding": True},
        )
        assert gen_res.status_code == 201, gen_res.text
        gen = gen_res.json()
        # 2 compulsory (Q1, Q2) + 2 either/or pairs in Sec B (Q3a/3b, Q4a/4b) + 2 pairs in Sec C (Q5a/5b, Q6a/6b) = 10 rows
        assert gen["question_count"] == 10
        # Effective marks count each a/b pair once: 2*2 + 2*6 + 2*10 = 36
        assert gen["total_marks"] == 36

        paper = client.get(f"/api/v1/papers/{gen['paper_id']}").json()
        numbers = [q["number"] for q in paper["questions"]]
        assert numbers == ["1", "2", "3a", "3b", "4a", "4b", "5a", "5b", "6a", "6b"]

        val_res = client.post("/api/v1/validation", json={"paper_id": gen["paper_id"], "blueprint_id": bp_id})
        assert val_res.status_code == 201, val_res.text
        mark_check = next(c for c in val_res.json()["checks"] if c["id"] == "val-marks")
        assert mark_check["passed"] is True, mark_check["detail"]


def test_cors_allows_deployed_frontend():
    with TestClient(app) as client:
        res = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://examforgue-ai-1ra1.onrender.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == "https://examforgue-ai-1ra1.onrender.com"

