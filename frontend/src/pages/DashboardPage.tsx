import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  FileText,
  Layers,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';
import type {
  CourseDocument,
  ExamBlueprint,
  ExamPaper,
  HealthResponse,
  NavRouteId,
} from '../types/domain';
import { summarizeDocuments, validatePaperQuality } from '../utils/validation';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { StatusDot } from '../components/ui/StatusDot';

interface DashboardPageProps {
  health: HealthResponse | null;
  healthState: 'loading' | 'connected' | 'offline';
  documents: CourseDocument[];
  blueprint: ExamBlueprint;
  paper: ExamPaper;
  onNavigate: (route: NavRouteId) => void;
}

const WORKFLOW_STEPS: Array<{
  step: string;
  title: string;
  summary: string;
  route: NavRouteId;
  actionLabel: string;
}> = [
  {
    step: '01',
    title: 'Upload & Generate',
    summary:
      'Upload your syllabus or question bank (PDF, DOCX, PPTX, or TXT up to 100 MB), pick compulsory or Either/Or (a/b) sections, and generate a complete question paper in one place.',
    route: 'workspace',
    actionLabel: 'Open Upload & Download',
  },
  {
    step: '02',
    title: 'Preview & Verify',
    summary:
      'Review the formatted question paper with — OR — dividers, check mark totals and duplicates, edit wording inline, or auto-repair any flagged item.',
    route: 'studio',
    actionLabel: 'Open Paper Preview',
  },
  {
    step: '03',
    title: 'Download Ready Files',
    summary:
      'Export directly as a print-ready PDF, editable Word (DOCX), structured JSON, or CSV coverage matrix with optional answer key right from the Upload & Download page.',
    route: 'workspace',
    actionLabel: 'Download Paper',
  },
];

const KEY_PRINCIPLES = [
  {
    icon: ShieldCheck,
    title: 'Source-Grounded Questions',
    detail:
      'Every generated question stays traceable to passages in your uploaded syllabus and question bank.',
  },
  {
    icon: Layers,
    title: 'Either/Or Choice Support',
    detail:
      'Supports compulsory questions and paired (a)/(b) internal-choice sections with accurate total marks.',
  },
  {
    icon: CheckCircle2,
    title: 'Simple & Private',
    detail:
      'No complex multi-page setup or paid API keys required. Everything runs directly in your workspace.',
  },
];

export function DashboardPage({
  health,
  healthState,
  documents,
  paper,
  onNavigate,
}: DashboardPageProps) {
  const docSummary = summarizeDocuments(documents);
  const paperMetrics = validatePaperQuality(paper);

  return (
    <div className="space-y-8">
      <section className="rounded-md border border-line bg-surface px-6 py-8 sm:px-8 sm:py-10">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-4">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-ink text-white">
                <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
              </div>
              <Badge variant="indigo">Official Overview</Badge>
              <Badge variant={health?.provider?.gemini_configured ? 'success' : 'outline'}>
                {health?.provider?.gemini_configured
                  ? `Powered by ${health.provider.gemini_model ?? 'Gemini'}`
                  : `v${health?.version ?? '2.0.0'}`}
              </Badge>
            </div>
            <h1 className="text-[28px] sm:text-[32px] font-semibold tracking-[-0.025em] leading-[1.15] text-ink">
              ExamForge AI — Question Paper Generator
            </h1>
            <p className="text-sm sm:text-[15px] leading-6 text-ink-secondary">
              Turn your syllabus and question bank into a clean, balanced examination paper
              with automatic mark checking, optional (a/b) questions, and instant PDF or Word
              downloads—all in a simple three-view workspace.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button variant="primary" size="md" onClick={() => onNavigate('workspace')}>
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                Upload &amp; Download Paper
              </Button>
              <Button variant="secondary" size="md" onClick={() => onNavigate('studio')}>
                <FileText className="h-4 w-4" aria-hidden="true" />
                Open Paper Preview
              </Button>
            </div>
          </div>

          <div className="w-full lg:w-64 shrink-0 rounded-md border border-line bg-canvas p-5 space-y-3">
            <div className="flex items-center justify-between border-b border-line pb-2.5">
              <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                Workspace
              </span>
              <StatusDot
                tone={
                  healthState === 'connected'
                    ? 'emerald'
                    : healthState === 'loading'
                      ? 'amber'
                      : 'neutral'
                }
                label={
                  healthState === 'connected'
                    ? 'Ready'
                    : healthState === 'loading'
                      ? 'Syncing'
                      : 'Offline'
                }
              />
            </div>
            <dl className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Course Files</dt>
                <dd className="font-mono font-semibold tabular-nums text-ink">
                  {docSummary.totalDocs}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Active Paper</dt>
                <dd className="font-mono font-medium text-ink">{paper.courseCode}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Total Marks</dt>
                <dd className="font-mono font-semibold tabular-nums text-ink">
                  {paper.totalMarks}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Grounding</dt>
                <dd className="font-mono font-semibold tabular-nums text-ink">
                  {(paperMetrics.averageGrounding * 100).toFixed(0)}%
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </section>

      <section aria-label="Core principles" className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {KEY_PRINCIPLES.map((pillar) => {
          const Icon = pillar.icon;
          return (
            <div key={pillar.title} className="rounded-md border border-line bg-surface p-5 space-y-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-md border border-line bg-subtle text-accent">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </div>
              <h2 className="text-sm font-semibold text-ink">{pillar.title}</h2>
              <p className="text-xs leading-5 text-ink-muted">{pillar.detail}</p>
            </div>
          );
        })}
      </section>

      <section className="rounded-md border border-line bg-surface overflow-hidden">
        <div className="border-b border-line px-6 py-4">
          <h2 className="text-sm font-semibold text-ink">How It Works</h2>
          <p className="text-xs text-ink-muted">Three simple steps from upload to finished paper.</p>
        </div>
        <div className="grid grid-cols-1 divide-y divide-line md:grid-cols-3 md:divide-y-0 md:divide-x">
          {WORKFLOW_STEPS.map((item) => (
            <button
              key={item.step}
              type="button"
              onClick={() => onNavigate(item.route)}
              className="group flex flex-col justify-between gap-3 px-6 py-5 text-left transition-colors hover:bg-subtle/40"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] font-semibold text-accent">
                    STEP {item.step}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-ink-muted group-hover:text-accent" />
                </div>
                <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                <p className="text-xs leading-5 text-ink-secondary">{item.summary}</p>
              </div>
              <span className="text-[11px] font-medium text-accent">{item.actionLabel}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
