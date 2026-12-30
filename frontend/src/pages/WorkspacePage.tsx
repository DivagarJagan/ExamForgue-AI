import { useCallback, useEffect, useRef, useState } from 'react';
import type { ChangeEvent, DragEvent } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  Eye,
  FileUp,
  Plus,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
  XCircle,
} from 'lucide-react';
import type {
  BlueprintSection,
  CourseDocument,
  DocumentChunk,
  ExamBlueprint,
  ExamPaper,
  ExportProfile,
  ExportRecord,
  PaperSummary,
} from '../types/domain';
import { formatBytes, formatShortDate, formatTimeAgo } from '../utils/format';
import {
  ALLOWED_FILE_EXTENSIONS,
  calculateBlueprintAllocatedMarks,
  calculateSectionMarks,
  MAX_UPLOAD_SIZE_BYTES,
  validateUploadFile,
} from '../utils/validation';
import { ApiError, examForgeApi, getExportDownloadUrl } from '../services/api';
import { ApiFeedbackBanner } from '../components/ui/ApiFeedbackBanner';
import { fromApiErrorPayload, type EndpointFeedback } from '../utils/apiFeedback';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { SectionHeader } from '../components/ui/SectionHeader';

interface WorkspacePageProps {
  documents: CourseDocument[];
  blueprint: ExamBlueprint;
  papers: PaperSummary[];
  paper: ExamPaper;
  onChangeBlueprint: (next: ExamBlueprint) => void;
  onRefreshDocuments: () => void;
  onSelectPaper: (paperId: string) => void;
  onPaperGenerated: (paperId: string) => void;
  onOpenPreview: () => void;
  onExportsChanged: () => void;
}

interface QueuedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  valid: boolean;
  errors: string[];
}

const CHOICE_POLICIES: BlueprintSection['choicePolicy'][] = [
  'Compulsory',
  'Either/Or (a or b)',
  'Answer any N-1',
  'Answer any N-2',
];

const QUESTION_FORMATS: Array<{ value: BlueprintSection['format']; label: string }> = [
  { value: 'Short Answer', label: 'Short Answer (2m)' },
  { value: 'Long Answer', label: 'Descriptive' },
  { value: 'Case Study', label: 'Scenario-based' },
  { value: 'MCQ', label: 'MCQ (1m only)' },
];

const EXPORT_BUTTONS: Array<{ id: ExportProfile['id']; label: string }> = [
  { id: 'pdf', label: 'PDF' },
  { id: 'docx', label: 'Word (DOCX)' },
  { id: 'json', label: 'JSON' },
  { id: 'csv', label: 'CSV' },
];

export function WorkspacePage({
  documents,
  blueprint,
  papers,
  paper,
  onChangeBlueprint,
  onRefreshDocuments,
  onSelectPaper,
  onPaperGenerated,
  onOpenPreview,
  onExportsChanged,
}: WorkspacePageProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [courseCodeInput, setCourseCodeInput] = useState('');
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [exportingFormat, setExportingFormat] = useState<ExportProfile['id'] | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [feedback, setFeedback] = useState<EndpointFeedback | null>(null);

  const [inspectedDoc, setInspectedDoc] = useState<CourseDocument | null>(null);
  const [inspectedChunks, setInspectedChunks] = useState<DocumentChunk[]>([]);
  const [loadingChunks, setLoadingChunks] = useState(false);

  const [institutionHeader, setInstitutionHeader] = useState(
    'SNS COLLEGE OF ENGINEERING | Kurumbapalayam (Po), Coimbatore – 641 107 | Autonomous Institution',
  );
  const [exports, setExports] = useState<ExportRecord[]>([]);

  const loadExports = useCallback(async () => {
    try {
      const items = await examForgeApi.listExports();
      setExports(items);
    } catch {
      // Keep empty list when offline
    }
  }, []);

  useEffect(() => {
    void loadExports();
  }, [loadExports]);

  const queueFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const next: QueuedFile[] = Array.from(fileList).map((file, idx) => {
      const check = validateUploadFile(file);
      return {
        id: `${file.name}-${Date.now()}-${idx}`,
        file,
        name: file.name,
        size: file.size,
        valid: check.valid,
        errors: check.errors,
      };
    });
    setQueue((prev) => [...next, ...prev]);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    queueFiles(event.dataTransfer.files);
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    queueFiles(event.target.files);
    if (inputRef.current) inputRef.current.value = '';
  };

  const handleUploadAll = async () => {
    const validItems = queue.filter((item) => item.valid);
    if (validItems.length === 0) return;
    setUploading(true);
    setFeedback(null);
    let totalPassages = 0;
    const newlyUploadedIds: string[] = [];
    try {
      for (const item of validItems) {
        const res = await examForgeApi.uploadDocument(
          item.file,
          '',
          courseCodeInput.trim() || 'AUTO',
        );
        totalPassages += res.chunk_count;
        newlyUploadedIds.push(res.document.id);
      }
      setQueue((prev) => prev.filter((item) => !item.valid));
      // Focus generation on the freshly uploaded documents so subjects never mix!
      setSelectedDocIds(newlyUploadedIds);
      setFeedback({
        title: `Uploaded ${validItems.length} document${validItems.length === 1 ? '' : 's'}`,
        statusCode: 201,
        endpoint: '',
        tone: 'success',
        message: `Indexed ${totalPassages} passage(s) and selected them for Step 2. Click "Generate Question Paper" below.`,
      });
      onRefreshDocuments();
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(fromApiErrorPayload('Upload failed', error.statusCode, '', error.message));
      } else {
        setFeedback({
          title: 'Upload unavailable',
          statusCode: 0,
          endpoint: '',
          tone: 'error',
          message: 'Unable to reach the workspace service. Please try again.',
        });
      }
    } finally {
      setUploading(false);
    }
  };

  const handleInspect = async (doc: CourseDocument) => {
    setInspectedDoc(doc);
    setInspectedChunks([]);
    setLoadingChunks(true);
    try {
      const detail = await examForgeApi.getDocumentDetail(doc.id);
      setInspectedChunks(detail.chunks);
    } catch {
      setInspectedChunks([]);
    } finally {
      setLoadingChunks(false);
    }
  };

  const handleDeleteDoc = async (doc: CourseDocument) => {
    try {
      await examForgeApi.deleteDocument(doc.id);
      if (inspectedDoc?.id === doc.id) {
        setInspectedDoc(null);
        setInspectedChunks([]);
      }
      setFeedback({
        title: 'Document removed',
        statusCode: 200,
        endpoint: '',
        tone: 'success',
        message: `Removed "${doc.title}" from your library.`,
      });
      onRefreshDocuments();
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(fromApiErrorPayload('Delete failed', error.statusCode, '', error.message));
      }
    }
  };

  const updateSection = (id: string, patch: Partial<BlueprintSection>) => {
    onChangeBlueprint({
      ...blueprint,
      sections: blueprint.sections.map((sec) => (sec.id === id ? { ...sec, ...patch } : sec)),
    });
  };

  const addSection = () => {
    const letter = String.fromCharCode(65 + blueprint.sections.length);
    onChangeBlueprint({
      ...blueprint,
      sections: [
        ...blueprint.sections,
        {
          id: `sec-${Date.now()}`,
          label: `Part ${letter}`,
          format: 'Long Answer',
          questionCount: 2,
          marksPerQuestion: 10,
          choicePolicy: 'Either/Or (a or b)',
        },
      ],
    });
  };

  const removeSection = (id: string) => {
    if (blueprint.sections.length <= 1) return;
    onChangeBlueprint({
      ...blueprint,
      sections: blueprint.sections.filter((sec) => sec.id !== id),
    });
  };

  const handleGenerate = async () => {
    setGenerating(true);
    setFeedback(null);
    try {
      const allocated = calculateBlueprintAllocatedMarks(blueprint);
      const saved = await examForgeApi.saveBlueprint({
        ...blueprint,
        totalMarks: allocated,
        isSynthetic: false,
      });
      onChangeBlueprint(saved);

      const userDocs = documents.filter((d) => !d.is_synthetic && d.status === 'indexed');
      const selectedValid = selectedDocIds.filter((id) =>
        documents.some((d) => d.id === id && d.status === 'indexed'),
      );
      const targetIds =
        selectedValid.length > 0
          ? selectedValid
          : (userDocs.length > 0 ? userDocs : documents.filter((d) => d.status === 'indexed')).map(
              (d) => d.id,
            );

      const job = await examForgeApi.generatePaper(saved.id, targetIds);
      if (job.paper_id) {
        onPaperGenerated(job.paper_id);
        setFeedback({
          title: 'Question paper generated',
          statusCode: 201,
          endpoint: '',
          tone: 'success',
          message: `Created ${job.question_count} questions (${job.total_marks} marks). Download it below or open Paper Preview.`,
        });
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(
          fromApiErrorPayload('Generation failed', error.statusCode, '', error.message),
        );
      } else {
        setFeedback({
          title: 'Generation unavailable',
          statusCode: 0,
          endpoint: '',
          tone: 'error',
          message: 'Unable to reach the workspace service. Please try again.',
        });
      }
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (format: ExportProfile['id']) => {
    setExportingFormat(format);
    setFeedback(null);
    try {
      const record = await examForgeApi.createExport(
        paper.id,
        format,
        false,
        false,
        institutionHeader,
      );
      setExports((prev) => [record, ...prev]);
      onExportsChanged();

      // Trigger immediate browser download
      const link = document.createElement('a');
      link.href = getExportDownloadUrl(record.download_url);
      link.download = record.filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      setFeedback({
        title: `Ready: ${record.filename}`,
        statusCode: 201,
        endpoint: '',
        tone: 'success',
        message: `${format.toUpperCase()} file created (${formatBytes(record.size_bytes)}) and download started.`,
      });
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(fromApiErrorPayload('Export failed', error.statusCode, '', error.message));
      } else {
        setFeedback({
          title: 'Download unavailable',
          statusCode: 0,
          endpoint: '',
          tone: 'error',
          message: 'Unable to reach the workspace service to create the file.',
        });
      }
    } finally {
      setExportingFormat(null);
    }
  };

  const handleDeleteExport = async (record: ExportRecord) => {
    try {
      await examForgeApi.deleteExport(record.id);
      setExports((prev) => prev.filter((item) => item.id !== record.id));
      onExportsChanged();
    } catch {
      // ignore quietly
    }
  };

  const toggleDocSelection = (docId: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId],
    );
  };

  const validQueuedCount = queue.filter((q) => q.valid).length;
  const allocatedMarks = calculateBlueprintAllocatedMarks(blueprint);
  const uploadedDocs = documents.filter((d) => !d.is_synthetic);
  const displayDocs = uploadedDocs.length > 0 ? uploadedDocs : documents;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Upload & Download"
        description="Upload your syllabus or question bank, generate a balanced question paper with optional (a/b) questions, and download it — all on one page."
        actions={
          <Button variant="secondary" size="sm" onClick={onOpenPreview}>
            Open Paper Preview
          </Button>
        }
      />

      <ApiFeedbackBanner feedback={feedback} onDismiss={() => setFeedback(null)} />

      {/* STEP 1 — UPLOAD */}
      <section className="rounded-md border border-line bg-surface p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">
              Step 1
            </span>
            <h2 className="text-base font-semibold text-ink">Upload Course Documents</h2>
          </div>
          {validQueuedCount > 0 ? (
            <Button
              variant="primary"
              size="sm"
              disabled={uploading}
              onClick={() => void handleUploadAll()}
            >
              <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
              {uploading ? 'Uploading…' : `Upload & Index (${validQueuedCount})`}
            </Button>
          ) : null}
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={(e) => {
            if ((e.target as HTMLElement).closest('button, input, label')) return;
            inputRef.current?.click();
          }}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          aria-label="Upload course documents up to 100 MB each"
          className={`flex min-h-[220px] cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center transition-all ${
            dragging
              ? 'border-accent bg-accent-soft/60'
              : 'border-line-strong bg-canvas/50 hover:border-accent/60 hover:bg-subtle/40'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ALLOWED_FILE_EXTENSIONS.map((ext) => `.${ext}`).join(',')}
            onChange={handleFileChange}
            className="sr-only"
          />
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-lg border border-line bg-surface text-ink-secondary">
            <UploadCloud className="h-6 w-6" aria-hidden="true" />
          </div>
          <p className="text-sm font-semibold text-ink">
            {dragging
              ? 'Release to add files'
              : 'Drag & drop PDF, DOCX, PPTX, or TXT files here'}
          </p>
          <p className="mt-1 text-xs text-ink-muted">
            Up to {formatBytes(MAX_UPLOAD_SIZE_BYTES)} per file · Supports Word tables &amp; multi-page notes
          </p>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
            <div className="flex h-10 items-center gap-2 rounded-md border border-line-strong bg-surface px-3">
              <label htmlFor="ws-course" className="text-[11px] font-medium text-ink-muted">
                Course
              </label>
              <input
                id="ws-course"
                type="text"
                value={courseCodeInput}
                onChange={(e) => setCourseCodeInput(e.target.value)}
                placeholder="Auto-detect"
                className="w-24 bg-transparent font-mono text-xs font-medium text-ink focus:outline-none"
              />
            </div>
            <Button
              variant="primary"
              size="md"
              className="h-10 px-5"
              onClick={() => inputRef.current?.click()}
            >
              <FileUp className="h-4 w-4" aria-hidden="true" />
              Browse Files
            </Button>
          </div>
        </div>

        {/* Pending queue */}
        {queue.length > 0 ? (
          <ul className="divide-y divide-line rounded-md border border-line bg-canvas">
            {queue.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  {item.valid ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                  ) : (
                    <XCircle className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
                  )}
                  <span className="truncate font-medium text-ink">{item.name}</span>
                  <span className="text-[11px] text-ink-muted tabular-nums">
                    {formatBytes(item.size)}
                  </span>
                </div>
                <Badge variant={item.valid ? 'success' : 'danger'}>
                  {item.valid ? 'Ready' : item.errors[0] || 'Invalid'}
                </Badge>
              </li>
            ))}
          </ul>
        ) : null}

        {/* Uploaded documents compact table with selection checkboxes */}
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
            <span className="font-medium text-ink-secondary">
              {uploadedDocs.length > 0
                ? `Select Files to Include (${selectedDocIds.length > 0 ? `${selectedDocIds.length} selected` : 'all'})`
                : `Sample Files (${documents.length})`}
            </span>
            {selectedDocIds.length > 0 ? (
              <button
                type="button"
                onClick={() => setSelectedDocIds([])}
                className="text-[11px] text-accent hover:underline"
              >
                Clear selection
              </button>
            ) : null}
          </div>
          <div className="overflow-x-auto rounded-md border border-line">
            <table className="w-full text-left text-xs">
              <tbody className="divide-y divide-line bg-surface">
                {displayDocs.map((doc) => {
                  const isChecked = selectedDocIds.includes(doc.id);
                  return (
                    <tr
                      key={doc.id}
                      className={isChecked ? 'bg-accent-soft/35' : 'hover:bg-subtle/30'}
                    >
                      <td className="w-10 pl-4 py-2.5">
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() => toggleDocSelection(doc.id)}
                          aria-label={`Include ${doc.title}`}
                          className="accent-accent"
                        />
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-ink">{doc.title}</div>
                        <div className="font-mono text-[10px] text-ink-muted">
                          {doc.filename} · {doc.course_code}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-ink-muted whitespace-nowrap tabular-nums">
                        {doc.page_count}p · {formatBytes(doc.size_bytes)}
                      </td>
                      <td className="px-3 py-2.5 text-ink-muted whitespace-nowrap">
                        {formatShortDate(doc.uploaded_at)}
                      </td>
                      <td className="px-4 py-2.5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => void handleInspect(doc)}
                          aria-label={`View content of ${doc.title}`}
                          className="rounded p-1.5 text-accent hover:bg-subtle"
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteDoc(doc)}
                          aria-label={`Delete ${doc.title}`}
                          className="rounded p-1.5 text-ink-muted hover:bg-subtle hover:text-red-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {inspectedDoc ? (
          <div className="rounded-md border border-accent-border bg-accent-soft/25 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">
                Indexed Passages — {inspectedDoc.title} ({inspectedChunks.length})
              </span>
              <button
                type="button"
                onClick={() => setInspectedDoc(null)}
                className="rounded p-1 text-ink-muted hover:bg-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {loadingChunks ? (
              <p className="text-xs text-ink-muted">Loading…</p>
            ) : (
              <ul className="max-h-56 space-y-2 overflow-y-auto pr-1 text-xs">
                {inspectedChunks.map((ch) => (
                  <li key={ch.id} className="rounded border border-line bg-surface p-2.5">
                    <div className="mb-1 text-[10px] font-medium text-ink-muted">
                      {inspectedDoc.file_type === 'pptx' ? 'Slide' : 'Page'} {ch.page_or_slide} ·{' '}
                      {ch.topic}
                    </div>
                    <p className="leading-5 text-ink-secondary">{ch.content}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : null}
      </section>

      {/* STEP 2 — GENERATE */}
      <section className="rounded-md border border-line bg-surface p-6 space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">
              Step 2
            </span>
            <h2 className="text-base font-semibold text-ink">Generate Question Paper</h2>
            <p className="text-xs text-ink-muted tabular-nums">
              {blueprint.sections.length} section(s) · {allocatedMarks} marks ·{' '}
              {blueprint.durationMinutes} min
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowAdvanced((prev) => !prev)}
            >
              {showAdvanced ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {showAdvanced ? 'Hide Settings' : 'Customize Sections'}
            </Button>
            <Button
              variant="primary"
              size="md"
              disabled={generating}
              onClick={() => void handleGenerate()}
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              {generating ? 'Generating…' : 'Generate Question Paper'}
            </Button>
          </div>
        </div>

        {showAdvanced ? (
          <div className="space-y-4 border-t border-line pt-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input
                type="text"
                value={blueprint.title}
                onChange={(e) => onChangeBlueprint({ ...blueprint, title: e.target.value })}
                placeholder="Paper title"
                className="h-9 rounded-md border border-line-strong bg-canvas px-3 text-xs text-ink sm:col-span-2 focus:border-accent focus:outline-none"
              />
              <input
                type="text"
                value={blueprint.courseCode}
                onChange={(e) => onChangeBlueprint({ ...blueprint, courseCode: e.target.value })}
                placeholder="Course code"
                className="h-9 rounded-md border border-line-strong bg-canvas px-3 font-mono text-xs text-ink focus:border-accent focus:outline-none"
              />
            </div>

            <div className="overflow-x-auto rounded-md border border-line">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line bg-subtle/50 text-[10px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  <tr>
                    <th className="px-3 py-2">Section</th>
                    <th className="px-3 py-2">Style</th>
                    <th className="px-3 py-2">Questions</th>
                    <th className="px-3 py-2">Marks ea.</th>
                    <th className="px-3 py-2">Choice Policy</th>
                    <th className="px-3 py-2 text-right">Total</th>
                    <th className="px-3 py-2" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {blueprint.sections.map((sec) => (
                    <tr key={sec.id}>
                      <td className="px-3 py-2">
                        <input
                          type="text"
                          value={sec.label}
                          onChange={(e) => updateSection(sec.id, { label: e.target.value })}
                          className="h-8 w-24 rounded border border-line-strong bg-canvas px-2 text-xs text-ink"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <select
                          value={sec.format}
                          onChange={(e) =>
                            updateSection(sec.id, {
                              format: e.target.value as BlueprintSection['format'],
                            })
                          }
                          className="h-8 rounded border border-line-strong bg-canvas px-2 text-xs text-ink"
                        >
                          {QUESTION_FORMATS.map((fmt) => (
                            <option key={fmt.value} value={fmt.value}>
                              {fmt.label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          min={1}
                          max={30}
                          value={sec.questionCount}
                          onChange={(e) =>
                            updateSection(sec.id, {
                              questionCount: Math.max(1, Number(e.target.value) || 1),
                            })
                          }
                          className="h-8 w-16 rounded border border-line-strong bg-canvas px-2 text-xs tabular-nums text-ink"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          min={1}
                          max={50}
                          value={sec.marksPerQuestion}
                          onChange={(e) =>
                            updateSection(sec.id, {
                              marksPerQuestion: Math.max(1, Number(e.target.value) || 1),
                            })
                          }
                          className="h-8 w-16 rounded border border-line-strong bg-canvas px-2 text-xs tabular-nums text-ink"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <select
                          value={sec.choicePolicy}
                          onChange={(e) =>
                            updateSection(sec.id, {
                              choicePolicy: e.target.value as BlueprintSection['choicePolicy'],
                            })
                          }
                          className="h-8 rounded border border-line-strong bg-canvas px-2 text-xs text-ink"
                        >
                          {CHOICE_POLICIES.map((p) => (
                            <option key={p} value={p}>
                              {p}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-3 py-2 text-right font-mono font-medium tabular-nums text-ink">
                        {calculateSectionMarks(sec)}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => removeSection(sec.id)}
                          disabled={blueprint.sections.length <= 1}
                          className="rounded p-1 text-ink-muted hover:text-red-700 disabled:opacity-30"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Button variant="secondary" size="sm" onClick={addSection}>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add Section
            </Button>
          </div>
        ) : null}
      </section>

      {/* STEP 3 — DOWNLOAD */}
      <section className="rounded-md border border-line bg-surface p-6 space-y-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">
              Step 3
            </span>
            <h2 className="text-base font-semibold text-ink">Download Question Paper</h2>
            <p className="text-xs text-ink-muted">
              Select a paper and download instantly as PDF, Word, JSON, or CSV.
            </p>
          </div>
          {papers.length > 0 ? (
            <select
              value={paper.id}
              onChange={(e) => onSelectPaper(e.target.value)}
              aria-label="Choose paper to download"
              className="h-9 max-w-[300px] rounded-md border border-line-strong bg-canvas px-3 text-xs font-medium text-ink focus:border-accent focus:outline-none"
            >
              {papers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.courseCode} · {item.totalMarks} marks ({item.questionCount}Q)
                </option>
              ))}
            </select>
          ) : null}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
          <div className="space-y-1.5 md:col-span-7">
            <label htmlFor="inst-header" className="block text-xs font-medium text-ink-secondary">
              Institution Name &amp; Details (use <code className="font-mono text-[11px]">|</code> to split lines)
            </label>
            <input
              id="inst-header"
              type="text"
              value={institutionHeader}
              onChange={(e) => setInstitutionHeader(e.target.value)}
              placeholder="College Name | Location | Autonomous"
              className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-xs text-ink focus:border-accent focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-2 md:col-span-5">
            {EXPORT_BUTTONS.map((btn) => (
              <Button
                key={btn.id}
                variant={btn.id === 'pdf' || btn.id === 'docx' ? 'primary' : 'secondary'}
                size="md"
                disabled={exportingFormat !== null}
                onClick={() => void handleDownload(btn.id)}
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                {exportingFormat === btn.id ? 'Preparing…' : btn.label}
              </Button>
            ))}
          </div>
        </div>

        {exports.length > 0 ? (
          <div className="space-y-2 border-t border-line pt-4">
            <div className="text-xs font-medium text-ink-secondary">
              Recent Downloads ({exports.length})
            </div>
            <ul className="divide-y divide-line rounded-md border border-line bg-canvas">
              {exports.slice(0, 8).map((item) => (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Badge variant="indigo">{item.format.toUpperCase()}</Badge>
                    <span className="truncate font-mono text-[11px] text-ink">{item.filename}</span>
                    <span className="text-[11px] text-ink-muted tabular-nums">
                      {formatBytes(item.size_bytes)} · {formatTimeAgo(item.created_at)}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <a
                      href={getExportDownloadUrl(item.download_url)}
                      download={item.filename}
                      className="inline-flex h-7 items-center gap-1 rounded border border-line-strong bg-surface px-2.5 text-[11px] font-medium text-ink hover:bg-subtle"
                    >
                      <ExternalLink className="h-3 w-3 text-accent" aria-hidden="true" />
                      Download
                    </a>
                    <button
                      type="button"
                      onClick={() => void handleDeleteExport(item)}
                      aria-label={`Delete ${item.filename}`}
                      className="rounded p-1 text-ink-muted hover:text-red-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>
    </div>
  );
}
