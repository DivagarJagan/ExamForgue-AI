from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    connected: bool
    engine: str
    schema_version: str
    document_records: int
    chunk_records: int = 0
    embedded_chunks: int = 0
    blueprint_records: int = 0
    paper_records: int = 0
    validation_records: int = 0
    export_records: int = 0
    error: Optional[str] = None


class ProviderStatus(BaseModel):
    active_provider: str
    gemini_enabled: bool
    gemini_configured: bool
    gemini_model: Optional[str] = None
    embedding_model: Optional[str] = None
    google_features: List[str] = Field(default_factory=list)
    note: str


class EndpointStatus(BaseModel):
    endpoint: str
    methods: List[str]
    status: Literal["implemented", "partial", "not_implemented"]
    note: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    stage: str
    environment: str
    timestamp: str
    gemini_integration: Literal["disabled_local_engine", "enabled_configured"]
    provider: ProviderStatus
    database: DatabaseHealth
    endpoints: List[EndpointStatus]


class DocumentSummary(BaseModel):
    id: str
    title: str
    course_code: str
    filename: str
    file_type: Literal["pdf", "docx", "pptx", "txt"]
    size_bytes: int
    page_count: int
    topic_count: int
    status: Literal["indexed", "pending_parse", "failed"]
    is_synthetic: bool = False
    uploaded_at: str


class DocumentChunkOut(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    page_or_slide: int
    topic: str
    content: str
    token_estimate: int
    chunking_method: str = "rule_based"
    created_at: str


class DocumentDetailResponse(BaseModel):
    document: DocumentSummary
    chunks: List[DocumentChunkOut]
    chunk_count: int


class DocumentListResponse(BaseModel):
    items: List[DocumentSummary]
    total: int
    data_source: Literal["sqlite_live"]
    disclaimer: str


class BlueprintSaveRequest(BaseModel):
    id: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=200)
    courseCode: str = Field(..., min_length=2, max_length=30)
    department: str = Field(default="Computer Science & Engineering", max_length=150)
    semester: str = Field(default="Semester V", max_length=80)
    durationMinutes: int = Field(..., ge=15, le=360)
    totalMarks: int = Field(..., ge=10, le=300)
    passingMarks: int = Field(default=40, ge=0, le=300)
    sections: List[Dict[str, Any]]
    topicWeights: List[Dict[str, Any]]
    bloomTargetPercent: Dict[str, int]
    isSynthetic: bool = False


class BlueprintRecord(BaseModel):
    id: str
    title: str
    courseCode: str
    department: str
    semester: str
    durationMinutes: int
    totalMarks: int
    passingMarks: int
    sections: List[Dict[str, Any]]
    topicWeights: List[Dict[str, Any]]
    bloomTargetPercent: Dict[str, int]
    isSynthetic: bool = False
    updatedAt: Optional[str] = None


class BlueprintListResponse(BaseModel):
    items: List[BlueprintRecord]
    total: int


class GenerationRequest(BaseModel):
    blueprint_id: str = Field(..., min_length=1, max_length=100)
    source_document_ids: List[str] = Field(default_factory=list)
    seed: Optional[int] = None
    strict_grounding: bool = True


class GenerationJobResponse(BaseModel):
    job_id: str
    status: Literal["completed", "failed", "running"]
    provider: str
    paper_id: Optional[str] = None
    blueprint_id: str
    question_count: int
    total_marks: int = 0
    source_document_ids: List[str] = Field(default_factory=list)
    notes: Optional[str] = None
    created_at: str


class ValidationRequest(BaseModel):
    paper_id: str = Field(..., min_length=1, max_length=100)
    blueprint_id: Optional[str] = None
    check_duplicates: bool = True
    check_bloom_alignment: bool = True
    check_mark_sum: bool = True


class ValidationCheckItem(BaseModel):
    id: str
    label: str
    passed: bool
    severity: Literal["error", "warning", "info"]
    detail: str


class DuplicatePair(BaseModel):
    question_a_id: str
    question_a_number: str
    question_b_id: str
    question_b_number: str
    similarity: float


class ValidationReportResponse(BaseModel):
    id: str
    paper_id: str
    blueprint_id: Optional[str] = None
    passed: bool
    overall_score: float
    mean_grounding: float
    flagged_count: int
    duplicate_pairs: List[DuplicatePair]
    checks: List[ValidationCheckItem]
    bloom_actual_marks: Dict[str, int]
    topic_actual_marks: Dict[str, int]
    created_at: str


class QuestionPatchRequest(BaseModel):
    prompt: Optional[str] = Field(default=None, min_length=5, max_length=2500)
    marks: Optional[int] = Field(default=None, ge=1, le=50)
    status: Optional[Literal["verified", "flagged", "edited"]] = None
    clear_issues: bool = False


class PaperSummary(BaseModel):
    id: str
    blueprintId: str
    title: str
    courseCode: str
    examDate: str
    durationMinutes: int
    totalMarks: int
    questionCount: int
    provider: str
    isSynthetic: bool
    createdAt: str


class PaperQuestionOut(BaseModel):
    id: str
    sectionLabel: str
    number: str
    prompt: str
    marks: int
    format: str
    bloomLevel: str
    difficulty: str
    topic: str
    sourceCitation: str
    groundingScore: float
    options: Optional[List[str]] = None
    answerSummary: str
    status: Literal["verified", "flagged", "edited"]
    issues: List[Dict[str, Any]]
    isSynthetic: bool


class PaperDetailResponse(BaseModel):
    id: str
    blueprintId: str
    title: str
    courseCode: str
    examDate: str
    durationMinutes: int
    totalMarks: int
    provider: str
    generalInstructions: List[str]
    questions: List[PaperQuestionOut]
    isSynthetic: bool
    createdAt: str


class RepairRequest(BaseModel):
    paper_id: str = Field(..., min_length=1, max_length=100)
    question_ids: List[str] = Field(default_factory=list)
    issue_codes: List[str] = Field(default_factory=list)
    preserve_difficulty: bool = True


class RepairedItem(BaseModel):
    repair_id: str
    question_id: str
    question_number: str
    previous_grounding: float
    new_grounding: float
    new_citation: str
    reason: str


class RepairResponse(BaseModel):
    paper_id: str
    provider: str
    repaired_count: int
    repaired_items: List[RepairedItem]
    score_before: Optional[float] = None
    score_after: Optional[float] = None
    validation_report: Optional[ValidationReportResponse] = None
    message: str


class RepairCandidate(BaseModel):
    candidate_id: str
    source_chunk_id: str
    source_citation: str
    topic: str
    bloom_level: str
    prompt: str
    options: Optional[List[str]] = None
    answer_summary: str
    grounding_score: float


class QuestionRepairSuggestion(BaseModel):
    question_id: str
    question_number: str
    current_prompt: str
    current_grounding: float
    candidates: List[RepairCandidate]


class RepairSuggestResponse(BaseModel):
    paper_id: str
    provider: str
    suggestions: List[QuestionRepairSuggestion]


class RepairHistoryRecord(BaseModel):
    id: str
    paper_id: str
    question_id: str
    previous_prompt: str
    new_prompt: str
    previous_citation: str
    new_citation: str
    previous_grounding: float
    new_grounding: float
    reason: str
    provider: str
    created_at: str


class ExportRequest(BaseModel):
    paper_id: str = Field(..., min_length=1, max_length=100)
    format: Literal["pdf", "docx", "json", "csv"] = "pdf"
    include_answer_key: bool = True
    include_blueprint_matrix: bool = False
    institution_header: Optional[str] = Field(default=None, max_length=200)


class ExportRecord(BaseModel):
    id: str
    paper_id: str
    paper_title: str
    format: Literal["pdf", "docx", "json", "csv"]
    filename: str
    size_bytes: int
    include_answer_key: bool
    include_blueprint_matrix: bool
    download_url: str
    created_at: str
