import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
  Save,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import type {
  ExamPaper,
  PaperQuestion,
  PaperSummary,
  RepairCandidate,
  ValidationReportResponse,
} from '../types/domain';
import { formatDuration } from '../utils/format';
import { isOrFollowupQuestion, validatePaperQuality } from '../utils/validation';
import { ApiError, examForgeApi } from '../services/api';
import { ApiFeedbackBanner } from '../components/ui/ApiFeedbackBanner';
import { fromApiErrorPayload, type EndpointFeedback } from '../utils/apiFeedback';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { SectionHeader } from '../components/ui/SectionHeader';
import { SyntheticNotice } from '../components/ui/SyntheticNotice';

interface PaperStudioPageProps {
  papers: PaperSummary[];
  paper: ExamPaper;
  onSelectPaper: (paperId: string) => void;
  onChangePaper: (next: ExamPaper) => void;
  latestReport: ValidationReportResponse | null;
  onValidationReport: (report: ValidationReportResponse) => void;
}

const STATUS_META: Record<
  PaperQuestion['status'],
  { label: string; variant: 'success' | 'warning' | 'indigo' }
> = {
  verified: { label: 'Verified', variant: 'success' },
  flagged: { label: 'Flagged', variant: 'warning' },
  edited: { label: 'Edited', variant: 'indigo' },
};

export function PaperStudioPage({
  papers,
  paper,
  onSelectPaper,
  onChangePaper,
  latestReport,
  onValidationReport,
}: PaperStudioPageProps) {
  const [selectedId, setSelectedId] = useState<string>(
    paper.questions[3]?.id ?? paper.questions[0]?.id ?? '',
  );
  const [sectionFilter, setSectionFilter] = useState<string>('all');
  const [feedback, setFeedback] = useState<EndpointFeedback | null>(null);
  const [busyAction, setBusyAction] = useState<'validate' | 'repair' | 'suggest' | 'save' | null>(
    null,
  );
  const [candidates, setCandidates] = useState<RepairCandidate[]>([]);

  const metrics = validatePaperQuality(paper);
  const activeChecks =
    latestReport && latestReport.paper_id === paper.id ? latestReport.checks : metrics.checks;

  const sections = Array.from(new Set(paper.questions.map((q) => q.sectionLabel)));
  const visibleQuestions = paper.questions.filter(
    (q) => sectionFilter === 'all' || q.sectionLabel === sectionFilter,
  );
  const selectedQuestion =
    paper.questions.find((q) => q.id === selectedId) ?? paper.questions[0] ?? null;

  const updateSelectedQuestionLocal = (patch: Partial<PaperQuestion>) => {
    if (!selectedQuestion) return;
    onChangePaper({
      ...paper,
      questions: paper.questions.map((question) =>
        question.id === selectedQuestion.id
          ? { ...question, ...patch, status: patch.status ?? 'edited' }
          : question,
      ),
    });
  };

  const persistSelectedQuestion = async (
    clearIssues = false,
    status?: PaperQuestion['status'],
    overridePrompt?: string,
  ) => {
    if (!selectedQuestion) return;
    setBusyAction('save');
    setFeedback(null);
    try {
      const updated = await examForgeApi.patchQuestion(paper.id, selectedQuestion.id, {
        prompt: overridePrompt ?? selectedQuestion.prompt,
        marks: selectedQuestion.marks,
        status: status ?? 'edited',
        clear_issues: clearIssues,
      });
      onChangePaper(updated);
      setCandidates([]);
      setFeedback({
        title: `Saved Question ${selectedQuestion.number}`,
        statusCode: 200,
        endpoint: `PATCH /api/v1/papers/${paper.id}/questions/${selectedQuestion.id}`,
        tone: 'success',
        message: clearIssues
          ? 'Issue resolved and saved.'
          : 'Question text updated successfully.',
      });
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(
          fromApiErrorPayload(
            'Could not save question edit',
            error.statusCode,
            `PATCH /api/v1/papers/${paper.id}/questions/${selectedQuestion.id}`,
            error.message,
            error.payload,
          ),
        );
      } else {
        setFeedback({
          title: 'Backend unreachable',
          statusCode: 0,
          endpoint: 'PATCH /api/v1/papers',
          tone: 'error',
          message: 'Changes are kept locally until the workspace service reconnects.',
        });
      }
    } finally {
      setBusyAction(null);
    }
  };

  const runServerValidation = async () => {
    setBusyAction('validate');
    setFeedback(null);
    try {
      const report = await examForgeApi.validatePaper(paper.id, paper.blueprintId);
      onValidationReport(report);
      const refreshed = await examForgeApi.getPaper(paper.id);
      onChangePaper(refreshed);
      setFeedback({
        title: `Validation complete — score ${report.overall_score}/100`,
        statusCode: 201,
        endpoint: 'POST /api/v1/validation',
        tone: report.flagged_count === 0 ? 'success' : 'info',
        message: `Checked mark sums, duplicate similarity (${report.duplicate_pairs.length} pairs), grounding (mean ${Math.round(report.mean_grounding * 100)}%), and Bloom alignment.`,
      });
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(
          fromApiErrorPayload(
            'Validation failed',
            error.statusCode,
            'POST /api/v1/validation',
            error.message,
            error.payload,
          ),
        );
      } else {
        setFeedback({
          title: 'Backend unreachable',
          statusCode: 0,
          endpoint: 'POST /api/v1/validation',
          tone: 'error',
          message: 'Unable to reach the workspace service to run validation.',
        });
      }
    } finally {
      setBusyAction(null);
    }
  };

  const runAutoRepair = async (targetIds?: string[]) => {
    setBusyAction('repair');
    setFeedback(null);
    const ids =
      targetIds ??
      paper.questions.filter((q) => q.status === 'flagged').map((q) => q.id);
    const issueCodes = Array.from(
      new Set(
        paper.questions
          .filter((q) => ids.includes(q.id))
          .flatMap((q) => q.issues.map((i) => i.code)),
      ),
    );
    try {
      const res = await examForgeApi.runRepair(
        paper.id,
        ids.length > 0 ? ids : selectedQuestion ? [selectedQuestion.id] : [],
        issueCodes,
      );
      if (res.validation_report) {
        onValidationReport(res.validation_report);
      }
      const refreshed = await examForgeApi.getPaper(paper.id);
      onChangePaper(refreshed);
      setCandidates([]);
      setFeedback({
        title: `Auto-repaired ${res.repaired_count} question${res.repaired_count === 1 ? '' : 's'}`,
        statusCode: 200,
        endpoint: 'POST /api/v1/repair',
        tone: 'success',
        message: res.message,
      });
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(
          fromApiErrorPayload(
            'Repair failed',
            error.statusCode,
            'POST /api/v1/repair',
            error.message,
            error.payload,
          ),
        );
      } else {
        setFeedback({
          title: 'Backend unreachable',
          statusCode: 0,
          endpoint: 'POST /api/v1/repair',
          tone: 'error',
          message: 'Unable to reach the workspace service to run question repair.',
        });
      }
    } finally {
      setBusyAction(null);
    }
  };

  const fetchSuggestions = async () => {
    if (!selectedQuestion) return;
    setBusyAction('suggest');
    setFeedback(null);
    try {
      const res = await examForgeApi.suggestRepairs(paper.id, [selectedQuestion.id]);
      const match = res.suggestions[0];
      setCandidates(match ? match.candidates : []);
      if (!match || match.candidates.length === 0) {
        setFeedback({
          title: 'No replacement candidates found',
          statusCode: 200,
          endpoint: 'POST /api/v1/repair/suggest',
          tone: 'info',
          message: 'Index additional course documents to unlock alternative grounded stems.',
        });
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setFeedback(
          fromApiErrorPayload(
            'Could not fetch suggestions',
            error.statusCode,
            'POST /api/v1/repair/suggest',
            error.message,
            error.payload,
          ),
        );
      }
    } finally {
      setBusyAction(null);
    }
  };

  const flaggedCount = paper.questions.filter((q) => q.status === 'flagged').length;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Paper Studio"
        description="Inspect typeset exam layout, save question edits, validate rubric compliance, and auto-repair flagged items with grounded citations."
        badge={
          <Badge variant={paper.isSynthetic ? 'neutral' : 'indigo'}>
            {paper.isSynthetic ? 'Seeded Demo Paper' : 'Generated Draft'}
          </Badge>
        }
        actions={
          <>
            {papers.length > 0 ? (
              <select
                value={paper.id}
                onChange={(e) => {
                  setCandidates([]);
                  onSelectPaper(e.target.value);
                }}
                aria-label="Select exam paper"
                className="h-8 max-w-[220px] rounded-md border border-line-strong bg-surface px-2.5 text-xs text-ink focus:border-accent focus:outline-none"
              >
                {papers.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.isSynthetic ? '[Demo] ' : '[Generated] '}
                    {item.courseCode} · {item.questionCount}Q ({item.totalMarks}m)
                  </option>
                ))}
              </select>
            ) : null}
            <Button
              variant="secondary"
              size="sm"
              disabled={busyAction !== null}
              onClick={() => void runServerValidation()}
            >
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              {busyAction === 'validate' ? 'Validating…' : 'Validate'}
            </Button>
            <Button
              variant="primary"
              size="sm"
              disabled={busyAction !== null}
              onClick={() => void runAutoRepair()}
            >
              <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
              {busyAction === 'repair'
                ? 'Repairing…'
                : flaggedCount > 0
                  ? `Repair Flagged (${flaggedCount})`
                  : 'Auto-Repair'}
            </Button>
          </>
        }
      />

      {paper.isSynthetic ? (
        <SyntheticNotice message="Viewing the sample CS-301 paper. You can validate quality, review replacement suggestions, auto-repair flagged questions, and save edits directly." />
      ) : null}

      <ApiFeedbackBanner feedback={feedback} onDismiss={() => setFeedback(null)} />

      {/* Validation summary strip */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {activeChecks.map((check) => (
          <div
            key={check.id}
            className="flex items-start gap-2.5 rounded-md border border-line bg-surface px-4 py-3 text-xs"
          >
            {check.passed ? (
              <CheckCircle2
                className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700"
                aria-hidden="true"
              />
            ) : (
              <AlertTriangle
                className={`mt-0.5 h-4 w-4 shrink-0 ${
                  check.severity === 'error' ? 'text-red-700' : 'text-amber-700'
                }`}
                aria-hidden="true"
              />
            )}
            <div>
              <div className="font-semibold text-ink">{check.label}</div>
              <div className="mt-0.5 text-[11px] leading-4 text-ink-muted">{check.detail}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <section
          aria-label="Exam paper preview"
          className="xl:col-span-8 rounded-md border border-line bg-surface overflow-hidden"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-subtle/40 px-5 py-2.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setSectionFilter('all')}
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  sectionFilter === 'all'
                    ? 'bg-ink text-white'
                    : 'text-ink-secondary hover:bg-subtle hover:text-ink'
                }`}
              >
                All Sections
              </button>
              {sections.map((section) => (
                <button
                  key={section}
                  type="button"
                  onClick={() => setSectionFilter(section)}
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    sectionFilter === section
                      ? 'bg-ink text-white'
                      : 'text-ink-secondary hover:bg-subtle hover:text-ink'
                  }`}
                >
                  {section}
                </button>
              ))}
            </div>
            <span className="text-[11px] text-ink-muted tabular-nums">
              Showing {visibleQuestions.length} items
            </span>
          </div>

          <div className="px-6 py-7 sm:px-10">
            {/* Centered institution details + two-column metadata (Left: Date, Time | Right: Max Marks, Course) */}
            <header className="border-b-2 border-ink pb-4 font-serif">
              <div className="text-center space-y-0.5">
                <p className="text-[15px] font-bold uppercase tracking-[0.03em] text-ink">
                  SNS COLLEGE OF ENGINEERING
                </p>
                <p className="text-xs text-ink-secondary">
                  Kurumbapalayam (Po), Coimbatore – 641 107 · Autonomous Institution
                </p>
                <h2 className="pt-2 text-base font-bold text-ink">{paper.title}</h2>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-4 text-xs font-semibold text-ink">
                <div className="space-y-1 text-left">
                  <div>Date: {paper.examDate}</div>
                  <div>Time: {formatDuration(paper.durationMinutes)}</div>
                </div>
                <div className="space-y-1 text-right">
                  <div>Max. Marks: {paper.totalMarks}</div>
                  <div>Course Code: {paper.courseCode}</div>
                </div>
              </div>
            </header>

            <div className="pt-2">
              {visibleQuestions.map((q, idx) => {
                const isSelected = selectedQuestion?.id === q.id;
                const prevQ = idx > 0 ? visibleQuestions[idx - 1] : null;
                const showSectionHeader = !prevQ || prevQ.sectionLabel !== q.sectionLabel;
                const showOrDivider =
                  !showSectionHeader &&
                  prevQ !== null &&
                  isOrFollowupQuestion(prevQ.number, q.number);
                return (
                  <div key={q.id}>
                    {showSectionHeader ? (
                      <h3 className="mt-5 mb-2 text-center font-serif text-sm font-bold uppercase tracking-[0.06em] text-ink">
                        {q.sectionLabel}
                      </h3>
                    ) : null}
                    {showOrDivider ? (
                      <div className="py-1 text-center font-serif text-xs font-bold tracking-[0.08em] text-ink-secondary">
                        (OR)
                      </div>
                    ) : null}
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedId(q.id);
                        setCandidates([]);
                      }}
                      className={`grid w-full grid-cols-[44px_1fr_52px] items-start gap-2 rounded px-2 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40 ${
                        isSelected ? 'bg-accent-soft/50' : 'hover:bg-subtle/40'
                      }`}
                    >
                      <span className="font-serif text-[14px] font-semibold text-ink tabular-nums">
                        {q.number}.
                      </span>
                      <div className="space-y-1.5 min-w-0">
                        <p className="font-serif text-[14.5px] leading-6 text-ink">{q.prompt}</p>
                        {q.options ? (
                          <ul className="grid grid-cols-1 gap-1 pt-0.5 font-serif text-[13px] text-ink-secondary sm:grid-cols-2">
                            {q.options.map((opt) => (
                              <li key={opt}>{opt}</li>
                            ))}
                          </ul>
                        ) : null}
                      </div>
                      <span className="text-right font-serif text-[14px] font-semibold text-ink tabular-nums">
                        ({q.marks})
                      </span>
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <aside className="xl:col-span-4 space-y-4">
          {selectedQuestion ? (
            <div className="sticky top-24 rounded-md border border-line bg-surface p-5 space-y-5">
              <div className="flex items-start justify-between gap-2 border-b border-line pb-3.5">
                <div>
                  <p className="font-mono text-[11px] text-ink-muted">
                    {selectedQuestion.sectionLabel} · Question {selectedQuestion.number}
                  </p>
                  <h3 className="mt-0.5 text-sm font-semibold text-ink">
                    Quality &amp; Repair Inspector
                  </h3>
                </div>
                <Badge variant={STATUS_META[selectedQuestion.status].variant}>
                  {STATUS_META[selectedQuestion.status].label}
                </Badge>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-md bg-subtle/60 p-2.5">
                  <div className="text-[11px] text-ink-muted">Bloom Level</div>
                  <div className="mt-0.5 font-medium text-ink">{selectedQuestion.bloomLevel}</div>
                </div>
                <div className="rounded-md bg-subtle/60 p-2.5">
                  <div className="text-[11px] text-ink-muted">Difficulty</div>
                  <div className="mt-0.5 font-medium text-ink">{selectedQuestion.difficulty}</div>
                </div>
                <div className="rounded-md bg-subtle/60 p-2.5">
                  <div className="text-[11px] text-ink-muted">Topic</div>
                  <div className="mt-0.5 font-medium text-ink truncate">
                    {selectedQuestion.topic}
                  </div>
                </div>
                <div className="rounded-md bg-subtle/60 p-2.5">
                  <div className="text-[11px] text-ink-muted">Grounding</div>
                  <div className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {(selectedQuestion.groundingScore * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="inspector-prompt"
                  className="block text-xs font-medium text-ink-secondary"
                >
                  Edit Prompt
                </label>
                <textarea
                  id="inspector-prompt"
                  rows={4}
                  value={selectedQuestion.prompt}
                  onChange={(e) => updateSelectedQuestionLocal({ prompt: e.target.value })}
                  className="w-full rounded-md border border-line-strong bg-canvas px-3 py-2 text-xs leading-5 text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
                />
                <div className="grid grid-cols-2 gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busyAction !== null}
                    onClick={() => void persistSelectedQuestion(false)}
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    Save Edit
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busyAction !== null}
                    onClick={() => void fetchSuggestions()}
                  >
                    <Lightbulb className="h-3.5 w-3.5" aria-hidden="true" />
                    {busyAction === 'suggest' ? 'Loading…' : 'Suggest Fix'}
                  </Button>
                </div>
              </div>

              {candidates.length > 0 ? (
                <div className="space-y-2 border-t border-line pt-4">
                  <div className="text-xs font-semibold text-ink">
                    Grounded Replacement Candidates
                  </div>
                  {candidates.map((cand) => (
                    <div
                      key={cand.candidate_id}
                      className="rounded-md border border-accent-border bg-accent-soft/40 p-3 text-xs space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="indigo">{cand.bloom_level}</Badge>
                        <span className="font-mono text-[10px] text-ink-muted tabular-nums">
                          Grounding {Math.round(cand.grounding_score * 100)}%
                        </span>
                      </div>
                      <p className="leading-4 text-ink">{cand.prompt}</p>
                      <Button
                        variant="primary"
                        size="sm"
                        className="w-full"
                        disabled={busyAction !== null}
                        onClick={() =>
                          void persistSelectedQuestion(true, 'verified', cand.prompt)
                        }
                      >
                        Apply Candidate
                      </Button>
                    </div>
                  ))}
                </div>
              ) : null}

              {selectedQuestion.issues.length > 0 ? (
                <div className="space-y-2 border-t border-line pt-4">
                  <div className="text-xs font-semibold text-ink">
                    Detected Issues ({selectedQuestion.issues.length})
                  </div>
                  {selectedQuestion.issues.map((issue) => (
                    <div
                      key={issue.id}
                      className="rounded-md border border-amber-200 bg-amber-50/70 p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] font-semibold text-amber-900">
                          {issue.code}
                        </span>
                        <Badge variant="warning">{issue.severity}</Badge>
                      </div>
                      <p className="leading-4 text-amber-950">{issue.message}</p>
                      <p className="text-[11px] leading-4 text-amber-900/80">
                        Suggestion: {issue.suggestion}
                      </p>
                    </div>
                  ))}
                  <Button
                    variant="primary"
                    size="sm"
                    className="w-full"
                    disabled={busyAction !== null}
                    onClick={() => void runAutoRepair([selectedQuestion.id])}
                  >
                    <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
                    Auto-Repair This Question
                  </Button>
                </div>
              ) : (
                <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50/70 px-3 py-2.5 text-xs text-emerald-900">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                  <span>No active warnings on this question.</span>
                </div>
              )}
            </div>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
