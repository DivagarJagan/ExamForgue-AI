export type NavRouteId = 'dashboard' | 'workspace' | 'studio';

export type BloomLevel =
  | 'Remember'
  | 'Understand'
  | 'Apply'
  | 'Analyze'
  | 'Evaluate'
  | 'Create';

export type DifficultyLevel = 'Easy' | 'Medium' | 'Hard';

export type QuestionFormat = 'MCQ' | 'Short Answer' | 'Long Answer' | 'Case Study';

export type DocumentStatus = 'indexed' | 'pending_parse' | 'failed';

export type DocumentFileType = 'pdf' | 'docx' | 'pptx' | 'txt';

export interface CourseDocument {
  id: string;
  title: string;
  course_code: string;
  filename: string;
  file_type: DocumentFileType;
  size_bytes: number;
  page_count: number;
  topic_count: number;
  status: DocumentStatus;
  is_synthetic: boolean;
  uploaded_at: string;
}

export interface BlueprintSection {
  id: string;
  label: string;
  format: QuestionFormat;
  questionCount: number;
  marksPerQuestion: number;
  choicePolicy: 'Compulsory' | 'Either/Or (a or b)' | 'Answer any N-1' | 'Answer any N-2';
}

export interface TopicWeightage {
  id: string;
  topic: string;
  unit: string;
  weightPercent: number;
  targetDifficulty: DifficultyLevel;
}

export interface ExamBlueprint {
  id: string;
  title: string;
  courseCode: string;
  department: string;
  semester: string;
  durationMinutes: number;
  totalMarks: number;
  passingMarks: number;
  sections: BlueprintSection[];
  topicWeights: TopicWeightage[];
  bloomTargetPercent: Record<BloomLevel, number>;
  isSynthetic: boolean;
}

export interface ValidationIssue {
  id: string;
  severity: 'error' | 'warning' | 'info';
  code: string;
  message: string;
  suggestion: string;
}

export interface PaperQuestion {
  id: string;
  sectionLabel: string;
  number: string;
  prompt: string;
  marks: number;
  format: QuestionFormat;
  bloomLevel: BloomLevel;
  difficulty: DifficultyLevel;
  topic: string;
  sourceCitation: string;
  groundingScore: number;
  options?: string[];
  answerSummary: string;
  status: 'verified' | 'flagged' | 'edited';
  issues: ValidationIssue[];
  isSynthetic: boolean;
}

export interface ExamPaper {
  id: string;
  blueprintId: string;
  title: string;
  courseCode: string;
  examDate: string;
  durationMinutes: number;
  totalMarks: number;
  generalInstructions: string[];
  questions: PaperQuestion[];
  isSynthetic: boolean;
}

export interface ValidationCheckResult {
  id: string;
  label: string;
  passed: boolean;
  severity: 'error' | 'warning' | 'info';
  detail: string;
}

export interface EndpointStatus {
  endpoint: string;
  methods: string[];
  status: 'implemented' | 'partial' | 'not_implemented';
  note: string;
}

export interface DatabaseHealth {
  connected: boolean;
  engine: string;
  schema_version: string;
  document_records: number;
  chunk_records?: number;
  blueprint_records?: number;
  paper_records?: number;
  validation_records?: number;
  export_records?: number;
  error?: string | null;
}

export interface ProviderStatus {
  active_provider: string;
  gemini_enabled: boolean;
  gemini_configured: boolean;
  gemini_model?: string | null;
  embedding_model?: string | null;
  google_features?: string[];
  note: string;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  stage: string;
  environment: string;
  timestamp: string;
  gemini_integration: 'disabled_stage_1' | 'disabled_stage_2' | 'disabled_local_engine' | 'enabled_configured';
  provider?: ProviderStatus;
  database: DatabaseHealth;
  endpoints: EndpointStatus[];
}

export interface RepairedItem {
  repair_id: string;
  question_id: string;
  question_number: string;
  previous_grounding: number;
  new_grounding: number;
  new_citation: string;
  reason: string;
}

export interface RepairResponse {
  paper_id: string;
  provider: string;
  repaired_count: number;
  repaired_items: RepairedItem[];
  score_before: number | null;
  score_after: number | null;
  validation_report: ValidationReportResponse | null;
  message: string;
}

export interface RepairCandidate {
  candidate_id: string;
  source_chunk_id: string;
  source_citation: string;
  topic: string;
  bloom_level: string;
  prompt: string;
  options?: string[] | null;
  answer_summary: string;
  grounding_score: number;
}

export interface QuestionRepairSuggestion {
  question_id: string;
  question_number: string;
  current_prompt: string;
  current_grounding: number;
  candidates: RepairCandidate[];
}

export interface RepairSuggestResponse {
  paper_id: string;
  provider: string;
  suggestions: QuestionRepairSuggestion[];
}

export interface RepairHistoryRecord {
  id: string;
  paper_id: string;
  question_id: string;
  previous_prompt: string;
  new_prompt: string;
  previous_citation: string;
  new_citation: string;
  previous_grounding: number;
  new_grounding: number;
  reason: string;
  provider: string;
  created_at: string;
}

export interface ExportRecord {
  id: string;
  paper_id: string;
  paper_title: string;
  format: 'pdf' | 'docx' | 'json' | 'csv';
  filename: string;
  size_bytes: number;
  include_answer_key: boolean;
  include_blueprint_matrix: boolean;
  download_url: string;
  created_at: string;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  page_or_slide: number;
  topic: string;
  content: string;
  token_estimate: number;
  created_at: string;
}

export interface DocumentDetailResponse {
  document: CourseDocument;
  chunks: DocumentChunk[];
  chunk_count: number;
}

export interface DocumentListResponse {
  items: CourseDocument[];
  total: number;
  data_source: 'sqlite_synthetic_seed' | 'sqlite_live';
  disclaimer: string;
}

export interface BlueprintListResponse {
  items: ExamBlueprint[];
  total: number;
}

export interface PaperSummary {
  id: string;
  blueprintId: string;
  title: string;
  courseCode: string;
  examDate: string;
  durationMinutes: number;
  totalMarks: number;
  questionCount: number;
  provider: string;
  isSynthetic: boolean;
  createdAt: string;
}

export interface GenerationJobResponse {
  job_id: string;
  status: 'completed' | 'failed' | 'running';
  provider: string;
  paper_id: string | null;
  blueprint_id: string;
  question_count: number;
  total_marks: number;
  source_document_ids: string[];
  notes?: string | null;
  created_at: string;
}

export interface DuplicatePair {
  question_a_id: string;
  question_a_number: string;
  question_b_id: string;
  question_b_number: string;
  similarity: number;
}

export interface ValidationReportResponse {
  id: string;
  paper_id: string;
  blueprint_id: string | null;
  passed: boolean;
  overall_score: number;
  mean_grounding: number;
  flagged_count: number;
  duplicate_pairs: DuplicatePair[];
  checks: ValidationCheckResult[];
  bloom_actual_marks: Record<string, number>;
  topic_actual_marks: Record<string, number>;
  created_at: string;
}

export interface NotImplementedResponse {
  error: 'not_implemented';
  status_code: number;
  endpoint: string;
  stage_planned: string;
  message: string;
  details?: Record<string, unknown> | null;
}

export interface ActivityEvent {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  target: string;
  category: 'upload' | 'blueprint' | 'validation' | 'export';
  isSynthetic: boolean;
}

export interface ExportProfile {
  id: 'pdf' | 'docx' | 'json' | 'csv';
  label: string;
  description: string;
  fileExtension: string;
  recommendedFor: string;
  backendStatus: 'implemented' | 'not_implemented';
}
