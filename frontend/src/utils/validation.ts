import type {
  BloomLevel,
  CourseDocument,
  DocumentFileType,
  ExamBlueprint,
  ExamPaper,
  ValidationCheckResult,
} from '../types/domain';

export const ALLOWED_FILE_EXTENSIONS: readonly DocumentFileType[] = ['pdf', 'docx', 'pptx', 'txt'];
export const MAX_UPLOAD_SIZE_BYTES = 100 * 1024 * 1024; // 100 MB

export interface FileValidationResult {
  valid: boolean;
  errors: string[];
  normalizedExtension: DocumentFileType | null;
}

export function validateUploadFile(file: Pick<File, 'name' | 'size'>): FileValidationResult {
  const errors: string[] = [];
  const parts = file.name.toLowerCase().split('.');
  const ext = parts.length > 1 ? parts[parts.length - 1] : '';
  const isAllowedExt = (ALLOWED_FILE_EXTENSIONS as readonly string[]).includes(ext);

  if (!isAllowedExt) {
    errors.push(
      `Unsupported file format ".${ext || 'unknown'}". Allowed formats: ${ALLOWED_FILE_EXTENSIONS.join(', ').toUpperCase()}.`,
    );
  }

  if (file.size === 0) {
    errors.push('File appears empty (0 bytes).');
  } else if (file.size > MAX_UPLOAD_SIZE_BYTES) {
    errors.push('File exceeds the 100 MB per-document limit.');
  }

  return {
    valid: errors.length === 0,
    errors,
    normalizedExtension: isAllowedExt ? (ext as DocumentFileType) : null,
  };
}

const CHOICE_PAIR_RE = /^(\d+)([ab])$/i;

export function isOrFollowupQuestion(prevNumber: string, currNumber: string): boolean {
  const prev = CHOICE_PAIR_RE.exec(prevNumber.trim());
  const curr = CHOICE_PAIR_RE.exec(currNumber.trim());
  return Boolean(
    prev &&
      curr &&
      prev[1] === curr[1] &&
      prev[2].toLowerCase() === 'a' &&
      curr[2].toLowerCase() === 'b',
  );
}

export function calculateEffectivePaperMarks(
  questions: Array<{ number: string; marks: number }>,
): number {
  let total = 0;
  const choiceGroups = new Map<string, number>();
  for (const q of questions) {
    const match = CHOICE_PAIR_RE.exec(q.number.trim());
    if (match) {
      const group = match[1];
      choiceGroups.set(group, Math.max(choiceGroups.get(group) ?? 0, q.marks));
    } else {
      total += q.marks;
    }
  }
  for (const val of choiceGroups.values()) {
    total += val;
  }
  return total;
}

export function calculateSectionMarks(section: ExamBlueprint['sections'][number]): number {
  const effectiveCount =
    section.choicePolicy === 'Answer any N-1'
      ? Math.max(section.questionCount - 1, 0)
      : section.choicePolicy === 'Answer any N-2'
        ? Math.max(section.questionCount - 2, 0)
        : section.questionCount;
  return effectiveCount * section.marksPerQuestion;
}

export function calculateBlueprintAllocatedMarks(blueprint: ExamBlueprint): number {
  return blueprint.sections.reduce((acc, section) => acc + calculateSectionMarks(section), 0);
}

export function calculateTopicWeightTotal(blueprint: ExamBlueprint): number {
  return blueprint.topicWeights.reduce((acc, item) => acc + item.weightPercent, 0);
}

export function calculateBloomTotal(blueprint: ExamBlueprint): number {
  return (Object.values(blueprint.bloomTargetPercent) as number[]).reduce(
    (acc, val) => acc + val,
    0,
  );
}

export function validateBlueprint(blueprint: ExamBlueprint): ValidationCheckResult[] {
  const results: ValidationCheckResult[] = [];
  const allocatedMarks = calculateBlueprintAllocatedMarks(blueprint);
  const topicWeightTotal = calculateTopicWeightTotal(blueprint);
  const bloomTotal = calculateBloomTotal(blueprint);

  results.push({
    id: 'bp-title',
    label: 'Metadata completeness',
    passed: blueprint.title.trim().length >= 5 && blueprint.courseCode.trim().length >= 3,
    severity: 'error',
    detail:
      blueprint.title.trim().length >= 5 && blueprint.courseCode.trim().length >= 3
        ? `Course ${blueprint.courseCode} and blueprint title meet naming rules.`
        : 'Provide a descriptive title (5+ chars) and course code (3+ chars).',
  });

  results.push({
    id: 'bp-marks',
    label: 'Section mark reconciliation',
    passed: allocatedMarks === blueprint.totalMarks,
    severity: 'error',
    detail:
      allocatedMarks === blueprint.totalMarks
        ? `Allocated marks (${allocatedMarks}) match target total (${blueprint.totalMarks}).`
        : `Allocated marks (${allocatedMarks}) differ from target total (${blueprint.totalMarks}) by ${allocatedMarks - blueprint.totalMarks}.`,
  });

  results.push({
    id: 'bp-topics',
    label: 'Topic weightage sums to 100%',
    passed: topicWeightTotal === 100,
    severity: 'warning',
    detail:
      topicWeightTotal === 100
        ? 'All unit weights balance exactly to 100%.'
        : `Current topic weight total is ${topicWeightTotal}% (expected 100%).`,
  });

  results.push({
    id: 'bp-bloom',
    label: 'Bloom taxonomy distribution sums to 100%',
    passed: bloomTotal === 100,
    severity: 'warning',
    detail:
      bloomTotal === 100
        ? 'Cognitive level targets balance exactly to 100%.'
        : `Current Bloom target total is ${bloomTotal}% (expected 100%).`,
  });

  results.push({
    id: 'bp-duration',
    label: 'Duration sanity check',
    passed: blueprint.durationMinutes >= 30 && blueprint.durationMinutes <= 300,
    severity: 'error',
    detail:
      blueprint.durationMinutes >= 30 && blueprint.durationMinutes <= 300
        ? `${blueprint.durationMinutes} minutes is within standard exam bounds (30–300 min).`
        : 'Exam duration must be between 30 and 300 minutes.',
  });

  return results;
}

export function validatePaperQuality(paper: ExamPaper): {
  checks: ValidationCheckResult[];
  bloomActualCounts: Record<BloomLevel, number>;
  averageGrounding: number;
  flaggedCount: number;
} {
  const sumMarks = calculateEffectivePaperMarks(paper.questions);
  const flaggedCount = paper.questions.filter((q) => q.status === 'flagged').length;
  const averageGrounding =
    paper.questions.length === 0
      ? 0
      : Math.round(
          (paper.questions.reduce((acc, q) => acc + q.groundingScore, 0) / paper.questions.length) *
            100,
        ) / 100;

  const bloomActualCounts: Record<BloomLevel, number> = {
    Remember: 0,
    Understand: 0,
    Apply: 0,
    Analyze: 0,
    Evaluate: 0,
    Create: 0,
  };

  for (const q of paper.questions) {
    bloomActualCounts[q.bloomLevel] += q.marks;
  }

  const checks: ValidationCheckResult[] = [
    {
      id: 'pq-marks',
      label: 'Mark total integrity',
      passed: sumMarks === paper.totalMarks,
      severity: 'error',
      detail:
        sumMarks === paper.totalMarks
          ? `Question marks sum to ${sumMarks}/${paper.totalMarks}.`
          : `Question marks sum to ${sumMarks}, expected ${paper.totalMarks}.`,
    },
    {
      id: 'pq-grounding',
      label: 'Mean source grounding >= 0.85',
      passed: averageGrounding >= 0.85,
      severity: 'warning',
      detail: `Average synthetic grounding score is ${(averageGrounding * 100).toFixed(0)}%.`,
    },
    {
      id: 'pq-flagged',
      label: 'No unresolved flagged items',
      passed: flaggedCount === 0,
      severity: 'warning',
      detail:
        flaggedCount === 0
          ? 'All questions pass Stage 1 client-side rubric checks.'
          : `${flaggedCount} question(s) carry review warnings requiring repair or manual edit.`,
    },
  ];

  return { checks, bloomActualCounts, averageGrounding, flaggedCount };
}

export function summarizeDocuments(docs: CourseDocument[]): {
  totalDocs: number;
  indexedDocs: number;
  totalPages: number;
  totalTopics: number;
} {
  return docs.reduce(
    (acc, doc) => ({
      totalDocs: acc.totalDocs + 1,
      indexedDocs: acc.indexedDocs + (doc.status === 'indexed' ? 1 : 0),
      totalPages: acc.totalPages + doc.page_count,
      totalTopics: acc.totalTopics + doc.topic_count,
    }),
    { totalDocs: 0, indexedDocs: 0, totalPages: 0, totalTopics: 0 },
  );
}
