import { buildApiUrl, env } from '../config/env';
import type {
  BlueprintListResponse,
  DocumentDetailResponse,
  DocumentListResponse,
  ExamBlueprint,
  ExamPaper,
  ExportProfile,
  ExportRecord,
  GenerationJobResponse,
  HealthResponse,
  NotImplementedResponse,
  PaperSummary,
  RepairHistoryRecord,
  RepairResponse,
  RepairSuggestResponse,
  ValidationReportResponse,
} from '../types/domain';

export class ApiError extends Error {
  public readonly statusCode: number;
  public readonly payload?: NotImplementedResponse | Record<string, unknown>;

  constructor(
    message: string,
    statusCode: number,
    payload?: NotImplementedResponse | Record<string, unknown>,
  ) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
    this.payload = payload;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const response = await fetch(buildApiUrl(path), {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body && !isFormData ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  });

  const contentType = response.headers.get('content-type') ?? '';
  const data = contentType.includes('application/json') ? await response.json() : null;

  if (!response.ok) {
    const message =
      (data && typeof data.message === 'string' && data.message) ||
      (data && typeof data.detail === 'string' && data.detail) ||
      `Request failed with HTTP ${response.status}`;
    throw new ApiError(message, response.status, data ?? undefined);
  }

  return data as T;
}

export function getExportDownloadUrl(downloadPath: string): string {
  if (/^https?:\/\//i.test(downloadPath)) return downloadPath;
  const normalized = downloadPath.startsWith('/') ? downloadPath : `/${downloadPath}`;
  return `${env.apiBaseUrl}${normalized}`;
}

export const examForgeApi = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/health');
  },

  listDocuments(): Promise<DocumentListResponse> {
    return requestJson<DocumentListResponse>('/documents');
  },

  uploadDocument(file: File, title: string, courseCode: string): Promise<DocumentDetailResponse> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', title);
    formData.append('course_code', courseCode);
    return requestJson<DocumentDetailResponse>('/documents', {
      method: 'POST',
      body: formData,
    });
  },

  getDocumentDetail(documentId: string): Promise<DocumentDetailResponse> {
    return requestJson<DocumentDetailResponse>(`/documents/${encodeURIComponent(documentId)}`);
  },

  deleteDocument(documentId: string): Promise<{ deleted: boolean; document_id: string }> {
    return requestJson<{ deleted: boolean; document_id: string }>(
      `/documents/${encodeURIComponent(documentId)}`,
      { method: 'DELETE' },
    );
  },

  listBlueprints(): Promise<BlueprintListResponse> {
    return requestJson<BlueprintListResponse>('/blueprints');
  },

  saveBlueprint(blueprint: ExamBlueprint): Promise<ExamBlueprint> {
    return requestJson<ExamBlueprint>('/blueprints', {
      method: 'POST',
      body: JSON.stringify(blueprint),
    });
  },

  listPapers(): Promise<PaperSummary[]> {
    return requestJson<PaperSummary[]>('/papers');
  },

  getPaper(paperId: string): Promise<ExamPaper> {
    return requestJson<ExamPaper>(`/papers/${encodeURIComponent(paperId)}`);
  },

  patchQuestion(
    paperId: string,
    questionId: string,
    patch: {
      prompt?: string;
      marks?: number;
      status?: 'verified' | 'flagged' | 'edited';
      clear_issues?: boolean;
    },
  ): Promise<ExamPaper> {
    return requestJson<ExamPaper>(
      `/papers/${encodeURIComponent(paperId)}/questions/${encodeURIComponent(questionId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(patch),
      },
    );
  },

  generatePaper(blueprintId: string, documentIds: string[]): Promise<GenerationJobResponse> {
    return requestJson<GenerationJobResponse>('/generation', {
      method: 'POST',
      body: JSON.stringify({
        blueprint_id: blueprintId,
        source_document_ids: documentIds,
        strict_grounding: true,
      }),
    });
  },

  validatePaper(paperId: string, blueprintId: string): Promise<ValidationReportResponse> {
    return requestJson<ValidationReportResponse>('/validation', {
      method: 'POST',
      body: JSON.stringify({
        paper_id: paperId,
        blueprint_id: blueprintId,
        check_duplicates: true,
        check_bloom_alignment: true,
        check_mark_sum: true,
      }),
    });
  },

  listValidationHistory(paperId: string): Promise<ValidationReportResponse[]> {
    return requestJson<ValidationReportResponse[]>(
      `/validation/history/${encodeURIComponent(paperId)}`,
    );
  },

  runRepair(
    paperId: string,
    questionIds: string[],
    issueCodes: string[] = ['LOW_GROUNDING', 'BLOOM_DRIFT'],
  ): Promise<RepairResponse> {
    return requestJson<RepairResponse>('/repair', {
      method: 'POST',
      body: JSON.stringify({
        paper_id: paperId,
        question_ids: questionIds,
        issue_codes: issueCodes,
        preserve_difficulty: true,
      }),
    });
  },

  suggestRepairs(paperId: string, questionIds: string[]): Promise<RepairSuggestResponse> {
    return requestJson<RepairSuggestResponse>('/repair/suggest', {
      method: 'POST',
      body: JSON.stringify({
        paper_id: paperId,
        question_ids: questionIds,
        issue_codes: [],
        preserve_difficulty: true,
      }),
    });
  },

  getRepairHistory(paperId: string): Promise<RepairHistoryRecord[]> {
    return requestJson<RepairHistoryRecord[]>(
      `/repair/history/${encodeURIComponent(paperId)}`,
    );
  },

  listExports(): Promise<ExportRecord[]> {
    return requestJson<ExportRecord[]>('/export');
  },

  createExport(
    paperId: string,
    format: ExportProfile['id'],
    includeAnswerKey: boolean,
    includeBlueprintMatrix: boolean,
    institutionHeader: string,
  ): Promise<ExportRecord> {
    return requestJson<ExportRecord>('/export', {
      method: 'POST',
      body: JSON.stringify({
        paper_id: paperId,
        format,
        include_answer_key: includeAnswerKey,
        include_blueprint_matrix: includeBlueprintMatrix,
        institution_header: institutionHeader,
      }),
    });
  },

  deleteExport(exportId: string): Promise<{ deleted: boolean; export_id: string }> {
    return requestJson<{ deleted: boolean; export_id: string }>(
      `/export/${encodeURIComponent(exportId)}`,
      { method: 'DELETE' },
    );
  },
};
