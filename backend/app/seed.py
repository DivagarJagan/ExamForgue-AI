import json

from app.database import get_db_connection

SYNTHETIC_DOCUMENTS = [
    {
        "id": "doc-syn-001",
        "title": "Operating Systems Syllabus & Unit Breakdown",
        "course_code": "CS-301",
        "filename": "CS301_OS_Syllabus_2026_SYNTHETIC.pdf",
        "file_type": "pdf",
        "size_bytes": 1_284_500,
        "page_count": 14,
        "topic_count": 5,
        "status": "indexed",
        "storage_path": None,
        "is_synthetic": 1,
        "uploaded_at": "2026-12-22T09:15:00Z",
    },
    {
        "id": "doc-syn-002",
        "title": "CPU Scheduling & Deadlocks Lecture Notes",
        "course_code": "CS-301",
        "filename": "Unit2_Scheduling_Deadlocks_SYNTHETIC.pptx",
        "file_type": "pptx",
        "size_bytes": 4_612_880,
        "page_count": 46,
        "topic_count": 4,
        "status": "indexed",
        "storage_path": None,
        "is_synthetic": 1,
        "uploaded_at": "2026-12-24T14:40:00Z",
    },
    {
        "id": "doc-syn-003",
        "title": "Virtual Memory & File Systems Lab Manual",
        "course_code": "CS-301",
        "filename": "OS_Memory_FS_Labs_SYNTHETIC.docx",
        "file_type": "docx",
        "size_bytes": 932_120,
        "page_count": 22,
        "topic_count": 4,
        "status": "indexed",
        "storage_path": None,
        "is_synthetic": 1,
        "uploaded_at": "2026-12-27T11:05:00Z",
    },
    {
        "id": "doc-syn-004",
        "title": "2025 Midterm Question Paper Reference",
        "course_code": "CS-301",
        "filename": "CS301_Midterm_2025_SYNTHETIC.pdf",
        "file_type": "pdf",
        "size_bytes": 418_300,
        "page_count": 5,
        "topic_count": 3,
        "status": "indexed",
        "storage_path": None,
        "is_synthetic": 1,
        "uploaded_at": "2026-12-28T16:20:00Z",
    },
]

SYNTHETIC_CHUNKS = [
    {
        "id": "chk-syn-001",
        "document_id": "doc-syn-001",
        "chunk_index": 0,
        "page_or_slide": 2,
        "topic": "Processes & Threads",
        "content": (
            "A process transitions among New, Ready, Running, Waiting (Blocked), and Terminated states. "
            "During a context switch, the kernel dispatcher saves hardware register context, program counter, "
            "and scheduling metadata into the Process Control Block (PCB) before loading the next process."
        ),
        "token_estimate": 49,
        "created_at": "2026-12-22T09:15:00Z",
    },
    {
        "id": "chk-syn-002",
        "document_id": "doc-syn-001",
        "chunk_index": 1,
        "page_or_slide": 4,
        "topic": "CPU Scheduling",
        "content": (
            "Shortest Job First (SJF) scheduling is provably optimal for minimizing average waiting time "
            "when burst times are known in advance. Preemptive SJF (SRTF) interrupts the running process if "
            "a newly arrived job has a shorter remaining burst time, while Round Robin enforces fairness via a fixed time quantum."
        ),
        "token_estimate": 55,
        "created_at": "2026-12-22T09:15:00Z",
    },
    {
        "id": "chk-syn-003",
        "document_id": "doc-syn-002",
        "chunk_index": 0,
        "page_or_slide": 14,
        "topic": "CPU Scheduling",
        "content": (
            "Evaluating CPU schedulers uses turnaround time (completion minus arrival), waiting time "
            "(turnaround minus burst), response time, and CPU utilization. Gantt charts visualize preemption "
            "points and context-switch overhead across FCFS, SRTF, priority scheduling, and Round Robin."
        ),
        "token_estimate": 46,
        "created_at": "2026-12-24T14:40:00Z",
    },
    {
        "id": "chk-syn-004",
        "document_id": "doc-syn-002",
        "chunk_index": 1,
        "page_or_slide": 29,
        "topic": "Synchronization & Deadlocks",
        "content": (
            "Deadlock arises only when all four Coffman conditions hold simultaneously: mutual exclusion, "
            "hold and wait, no preemption, and circular wait. Kernel prevention strategies break circular wait "
            "via global lock ordering or eliminate hold and wait using atomic resource acquisition."
        ),
        "token_estimate": 48,
        "created_at": "2026-12-24T14:40:00Z",
    },
    {
        "id": "chk-syn-005",
        "document_id": "doc-syn-002",
        "chunk_index": 2,
        "page_or_slide": 35,
        "topic": "Synchronization & Deadlocks",
        "content": (
            "The bounded-buffer Producer-Consumer problem relies on counting semaphores empty and full plus "
            "a binary mutex semaphore. Calling wait(mutex) before wait(empty) risks deadlock whenever the buffer "
            "is full because the producer blocks while holding the mutex needed by the consumer."
        ),
        "token_estimate": 49,
        "created_at": "2026-12-24T14:40:00Z",
    },
    {
        "id": "chk-syn-006",
        "document_id": "doc-syn-003",
        "chunk_index": 0,
        "page_or_slide": 9,
        "topic": "Virtual Memory & Paging",
        "content": (
            "Belady's anomaly occurs under FIFO page replacement when increasing allocated frames raises "
            "the total page faults. Least Recently Used (LRU) avoids this anomaly because it satisfies the "
            "stack inclusion property: pages resident with n frames are always a subset of pages with n+1 frames."
        ),
        "token_estimate": 53,
        "created_at": "2026-12-27T11:05:00Z",
    },
    {
        "id": "chk-syn-007",
        "document_id": "doc-syn-003",
        "chunk_index": 1,
        "page_or_slide": 14,
        "topic": "Virtual Memory & Paging",
        "content": (
            "In a 32-bit virtual address space with 4 KB pages and 4-byte page table entries, the page offset "
            "requires 12 bits. A two-level page table partitions the remaining 20 bits into a 10-bit outer index "
            "and a 10-bit inner index, bounding the outer directory to 4 KB per process."
        ),
        "token_estimate": 57,
        "created_at": "2026-12-27T11:05:00Z",
    },
    {
        "id": "chk-syn-008",
        "document_id": "doc-syn-003",
        "chunk_index": 2,
        "page_or_slide": 19,
        "topic": "File Systems & I/O",
        "content": (
            "Inode-based indexed allocation stores direct pointers for small metadata files alongside single-, "
            "double-, and triple-indirect blocks (or extents) for large sequential logs. Compared to contiguous "
            "and linked allocation, it minimizes external fragmentation while supporting fast random access."
        ),
        "token_estimate": 45,
        "created_at": "2026-12-27T11:05:00Z",
    },
    {
        "id": "chk-syn-009",
        "document_id": "doc-syn-004",
        "chunk_index": 0,
        "page_or_slide": 3,
        "topic": "Virtual Memory & Paging",
        "content": (
            "Thrashing occurs when a process spends more time paging than executing instructions because its "
            "working set exceeds available physical frames. Working-Set tracking paired with the Clock "
            "(Second-Chance) reference-bit approximation helps suspend low-priority jobs before thrashing cascades."
        ),
        "token_estimate": 46,
        "created_at": "2026-12-28T16:20:00Z",
    },
]

SYNTHETIC_BLUEPRINT_SPEC = {
    "id": "bp-syn-001",
    "title": "End-Semester Examination — Operating Systems (Form A)",
    "courseCode": "CS-301",
    "department": "Computer Science & Engineering",
    "semester": "Semester V (Synthetic)",
    "durationMinutes": 180,
    "totalMarks": 100,
    "passingMarks": 40,
    "isSynthetic": True,
    "sections": [
        {
            "id": "sec-a",
            "label": "Section A",
            "format": "Short Answer",
            "questionCount": 10,
            "marksPerQuestion": 2,
            "choicePolicy": "Compulsory",
        },
        {
            "id": "sec-b",
            "label": "Section B",
            "format": "Short Answer",
            "questionCount": 6,
            "marksPerQuestion": 6,
            "choicePolicy": "Answer any N-1",
        },
        {
            "id": "sec-c",
            "label": "Section C",
            "format": "Long Answer",
            "questionCount": 5,
            "marksPerQuestion": 10,
            "choicePolicy": "Compulsory",
        },
    ],
    "topicWeights": [
        {"id": "t-1", "topic": "Processes & Threads", "unit": "Unit 1", "weightPercent": 15, "targetDifficulty": "Easy"},
        {"id": "t-2", "topic": "CPU Scheduling", "unit": "Unit 2", "weightPercent": 20, "targetDifficulty": "Medium"},
        {"id": "t-3", "topic": "Synchronization & Deadlocks", "unit": "Unit 2", "weightPercent": 20, "targetDifficulty": "Hard"},
        {"id": "t-4", "topic": "Virtual Memory & Paging", "unit": "Unit 3", "weightPercent": 25, "targetDifficulty": "Medium"},
        {"id": "t-5", "topic": "File Systems & I/O", "unit": "Unit 4", "weightPercent": 20, "targetDifficulty": "Medium"},
    ],
    "bloomTargetPercent": {
        "Remember": 10,
        "Understand": 20,
        "Apply": 30,
        "Analyze": 25,
        "Evaluate": 10,
        "Create": 5,
    },
}

SYNTHETIC_PAPER_QUESTIONS = [
    {
        "id": "q-syn-01",
        "order_index": 0,
        "section_label": "Section A",
        "number": "1",
        "prompt": "Which of the following CPU scheduling algorithms is provably optimal with respect to minimizing average waiting time for a known set of burst times?",
        "marks": 2,
        "format": "MCQ",
        "bloom_level": "Remember",
        "difficulty": "Easy",
        "topic": "CPU Scheduling",
        "source_chunk_id": "chk-syn-002",
        "source_citation": "CS301_OS_Syllabus_2026_SYNTHETIC.pdf · p. 4",
        "grounding_score": 0.96,
        "options": [
            "A. First-Come, First-Served (FCFS)",
            "B. Shortest Job First (SJF)",
            "C. Round Robin (time quantum = 4 ms)",
            "D. Multi-Level Feedback Queue",
        ],
        "answer_summary": "B — Shortest Job First minimizes average waiting time by executing shorter bursts ahead of longer ones.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-02",
        "order_index": 1,
        "section_label": "Section A",
        "number": "2",
        "prompt": "When a process transitions from the Running state to the Blocked (Waiting) state because it initiated disk I/O, which component saves its register context?",
        "marks": 2,
        "format": "MCQ",
        "bloom_level": "Understand",
        "difficulty": "Easy",
        "topic": "Processes & Threads",
        "source_chunk_id": "chk-syn-001",
        "source_citation": "CS301_OS_Syllabus_2026_SYNTHETIC.pdf · p. 2",
        "grounding_score": 0.93,
        "options": [
            "A. Long-term job scheduler",
            "B. Kernel dispatcher / context switch routine",
            "C. User-level thread library exclusively",
            "D. Translation Lookaside Buffer (TLB)",
        ],
        "answer_summary": "B — The dispatcher performs the context switch and saves hardware state into the Process Control Block (PCB).",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-03",
        "order_index": 2,
        "section_label": "Section B",
        "number": "3",
        "prompt": "Compare Belady's anomaly under FIFO page replacement with the stack property of LRU. Provide a concise reference string of length 7–12 demonstrating why LRU avoids the anomaly.",
        "marks": 6,
        "format": "Short Answer",
        "bloom_level": "Analyze",
        "difficulty": "Medium",
        "topic": "Virtual Memory & Paging",
        "source_chunk_id": "chk-syn-006",
        "source_citation": "OS_Memory_FS_Labs_SYNTHETIC.docx · p. 9",
        "grounding_score": 0.91,
        "options": None,
        "answer_summary": "Explain inclusion property: set of pages in memory with n frames is always a subset of pages with n+1 frames for LRU.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-04",
        "order_index": 3,
        "section_label": "Section B",
        "number": "4",
        "prompt": "Describe how modern cloud hypervisors mitigate noisy-neighbor contention during GPU virtualization.",
        "marks": 6,
        "format": "Short Answer",
        "bloom_level": "Understand",
        "difficulty": "Medium",
        "topic": "Processes & Threads",
        "source_chunk_id": None,
        "source_citation": "Unmatched — outside indexed CS-301 scope",
        "grounding_score": 0.58,
        "options": None,
        "answer_summary": "Flagged synthetic item illustrating Stage 2 source-grounding diagnostics.",
        "status": "flagged",
        "issues": [
            {
                "id": "iss-01",
                "severity": "warning",
                "code": "LOW_GROUNDING",
                "message": "Grounding score (58%) falls below the 85% threshold for CS-301 indexed notes.",
                "suggestion": "Replace with a question grounded in Unit 1 kernel threads or process isolation.",
            },
            {
                "id": "iss-02",
                "severity": "info",
                "code": "BLOOM_DRIFT",
                "message": "Section B targets Apply/Analyze; current phrasing tests Understand.",
                "suggestion": "Reframe prompt to ask students to compare or evaluate isolation strategies.",
            },
        ],
    },
    {
        "id": "q-syn-05",
        "order_index": 4,
        "section_label": "Section B",
        "number": "5",
        "prompt": "Explain Coffman's four necessary conditions for deadlock and map each condition to one practical prevention strategy used in general-purpose kernels.",
        "marks": 6,
        "format": "Short Answer",
        "bloom_level": "Understand",
        "difficulty": "Easy",
        "topic": "Synchronization & Deadlocks",
        "source_chunk_id": "chk-syn-004",
        "source_citation": "Unit2_Scheduling_Deadlocks_SYNTHETIC.pptx · Slide 29",
        "grounding_score": 0.94,
        "options": None,
        "answer_summary": "Mutual exclusion, hold and wait, no preemption, and circular wait with lock ordering / timeout prevention.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-06",
        "order_index": 5,
        "section_label": "Section C",
        "number": "6",
        "prompt": "Given four processes with arrival times (0, 2, 4, 5) ms and CPU bursts (7, 4, 1, 4) ms, construct Gantt charts for Preemptive SJF (SRTF) and Round Robin (q = 3 ms). Compute average waiting time and average turnaround time for each.",
        "marks": 10,
        "format": "Long Answer",
        "bloom_level": "Apply",
        "difficulty": "Medium",
        "topic": "CPU Scheduling",
        "source_chunk_id": "chk-syn-003",
        "source_citation": "Unit2_Scheduling_Deadlocks_SYNTHETIC.pptx · Slide 14",
        "grounding_score": 0.97,
        "options": None,
        "answer_summary": "SRTF avg WT = 3.0 ms, TAT = 7.0 ms; verify tie-breaking assumption for RR explicitly.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-07",
        "order_index": 6,
        "section_label": "Section C",
        "number": "7",
        "prompt": "Design a starvation-free solution to the bounded-buffer Producer–Consumer problem using counting semaphores and a mutex. Analyze what happens if the wait(mutex) and wait(empty) calls are accidentally swapped.",
        "marks": 10,
        "format": "Long Answer",
        "bloom_level": "Analyze",
        "difficulty": "Hard",
        "topic": "Synchronization & Deadlocks",
        "source_chunk_id": "chk-syn-005",
        "source_citation": "Unit2_Scheduling_Deadlocks_SYNTHETIC.pptx · Slide 35",
        "grounding_score": 0.92,
        "options": None,
        "answer_summary": "Swapping waits causes deadlock when the buffer is full because producer holds mutex while blocking on empty.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-08",
        "order_index": 7,
        "section_label": "Section C",
        "number": "8",
        "prompt": "A 32-bit virtual address space uses 4 KB pages and a two-level page table. Calculate page offset bits, outer/inner index bits, and maximum page table memory overhead per process assuming 4-byte entries.",
        "marks": 10,
        "format": "Long Answer",
        "bloom_level": "Apply",
        "difficulty": "Medium",
        "topic": "Virtual Memory & Paging",
        "source_chunk_id": "chk-syn-007",
        "source_citation": "OS_Memory_FS_Labs_SYNTHETIC.docx · p. 14",
        "grounding_score": 0.95,
        "options": None,
        "answer_summary": "Offset = 12 bits; 10-bit outer + 10-bit inner index; outer table = 4 KB, full inner tables = 4 MB max.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-09",
        "order_index": 8,
        "section_label": "Section C",
        "number": "9",
        "prompt": "Critically evaluate inode-based indexed allocation against contiguous and linked allocation for a mixed workload containing both 2 KB metadata files and 500 MB streaming logs.",
        "marks": 10,
        "format": "Long Answer",
        "bloom_level": "Evaluate",
        "difficulty": "Hard",
        "topic": "File Systems & I/O",
        "source_chunk_id": "chk-syn-008",
        "source_citation": "OS_Memory_FS_Labs_SYNTHETIC.docx · p. 19",
        "grounding_score": 0.89,
        "options": None,
        "answer_summary": "Direct pointers give O(1) small-file reads; indirect/extent trees avoid external fragmentation for large files.",
        "status": "verified",
        "issues": [],
    },
    {
        "id": "q-syn-10",
        "order_index": 9,
        "section_label": "Section C",
        "number": "10",
        "prompt": "Propose an adaptive page-replacement policy that blends Working-Set tracking with Clock (Second-Chance) hardware reference bits to prevent thrashing under bursty memory demand.",
        "marks": 10,
        "format": "Long Answer",
        "bloom_level": "Create",
        "difficulty": "Hard",
        "topic": "Virtual Memory & Paging",
        "source_chunk_id": "chk-syn-009",
        "source_citation": "CS301_Midterm_2025_SYNTHETIC.pdf · p. 3",
        "grounding_score": 0.87,
        "options": None,
        "answer_summary": "Specify tracking window, eviction criteria, and fallback suspension threshold when aggregate WSS exceeds RAM.",
        "status": "verified",
        "issues": [],
    },
]


def seed_synthetic_data() -> None:
    """Populate SQLite with clearly labeled synthetic demo records if missing."""
    with get_db_connection() as conn:
        existing_docs = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()
        if existing_docs and int(existing_docs["cnt"]) == 0:
            conn.executemany(
                """
                INSERT INTO documents (
                    id, title, course_code, filename, file_type, size_bytes,
                    page_count, topic_count, status, storage_path, is_synthetic, uploaded_at
                ) VALUES (
                    :id, :title, :course_code, :filename, :file_type, :size_bytes,
                    :page_count, :topic_count, :status, :storage_path, :is_synthetic, :uploaded_at
                )
                """,
                SYNTHETIC_DOCUMENTS,
            )

        existing_chunks = conn.execute("SELECT COUNT(*) AS cnt FROM document_chunks").fetchone()
        if existing_chunks and int(existing_chunks["cnt"]) == 0:
            conn.executemany(
                """
                INSERT OR IGNORE INTO document_chunks (
                    id, document_id, chunk_index, page_or_slide, topic,
                    content, token_estimate, created_at
                ) VALUES (
                    :id, :document_id, :chunk_index, :page_or_slide, :topic,
                    :content, :token_estimate, :created_at
                )
                """,
                SYNTHETIC_CHUNKS,
            )

        # Ensure doc-syn-003 reflects indexed status when chunks exist
        conn.execute(
            "UPDATE documents SET status = 'indexed' WHERE id = 'doc-syn-003' AND is_synthetic = 1"
        )

        # Ensure default synthetic blueprint exists with full spec_json
        existing_bp = conn.execute(
            "SELECT id, spec_json FROM blueprints WHERE id = 'bp-syn-001'"
        ).fetchone()
        spec_str = json.dumps(SYNTHETIC_BLUEPRINT_SPEC)
        if not existing_bp:
            conn.execute(
                """
                INSERT INTO blueprints (
                    id, title, course_code, total_marks, duration_minutes,
                    status, spec_json, is_synthetic, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'draft', ?, 1, '2026-12-28T10:00:00Z', '2026-12-28T10:00:00Z')
                """,
                (
                    SYNTHETIC_BLUEPRINT_SPEC["id"],
                    SYNTHETIC_BLUEPRINT_SPEC["title"],
                    SYNTHETIC_BLUEPRINT_SPEC["courseCode"],
                    SYNTHETIC_BLUEPRINT_SPEC["totalMarks"],
                    SYNTHETIC_BLUEPRINT_SPEC["durationMinutes"],
                    spec_str,
                ),
            )
        elif not existing_bp["spec_json"]:
            conn.execute(
                "UPDATE blueprints SET spec_json = ?, updated_at = '2026-12-28T10:00:00Z' WHERE id = 'bp-syn-001'",
                (spec_str,),
            )

        existing_paper = conn.execute(
            "SELECT id FROM papers WHERE id = 'paper-syn-001'"
        ).fetchone()
        if not existing_paper:
            conn.execute(
                """
                INSERT INTO papers (
                    id, blueprint_id, title, course_code, exam_date, duration_minutes,
                    total_marks, general_instructions_json, provider, source_document_ids_json,
                    is_synthetic, created_at, updated_at
                ) VALUES (
                    'paper-syn-001', 'bp-syn-001',
                    'End-Semester Examination — Operating Systems',
                    'CS-301', '2027-01-18', 180, 100, ?, 'synthetic_demo', ?,
                    1, '2026-12-28T10:05:00Z', '2026-12-28T10:05:00Z'
                )
                """,
                (
                    json.dumps(
                        [
                            "All questions in Section A and Section C are compulsory unless explicitly noted.",
                            "Illustrate scheduling timelines, Gantt charts, and page tables neatly where applicable.",
                            "State any reasonable assumption clearly before proceeding with a numerical derivation.",
                            "SYNTHETIC DEMO PAPER — seeded in SQLite for Stage 2 validation and preview.",
                        ]
                    ),
                    json.dumps(["doc-syn-001", "doc-syn-002", "doc-syn-003", "doc-syn-004"]),
                ),
            )
            for q in SYNTHETIC_PAPER_QUESTIONS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO paper_questions (
                        id, paper_id, order_index, section_label, number, prompt, marks,
                        format, bloom_level, difficulty, topic, source_chunk_id,
                        source_citation, grounding_score, options_json, answer_summary,
                        status, issues_json, is_synthetic
                    ) VALUES (?, 'paper-syn-001', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        q["id"],
                        q["order_index"],
                        q["section_label"],
                        q["number"],
                        q["prompt"],
                        q["marks"],
                        q["format"],
                        q["bloom_level"],
                        q["difficulty"],
                        q["topic"],
                        q["source_chunk_id"],
                        q["source_citation"],
                        q["grounding_score"],
                        json.dumps(q["options"]) if q["options"] is not None else None,
                        q["answer_summary"],
                        q["status"],
                        json.dumps(q["issues"]),
                    ),
                )

        conn.commit()
