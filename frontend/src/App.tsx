import { useCallback, useEffect, useState } from 'react';
import { AppShell } from './components/layout/AppShell';
import {
  INITIAL_SYNTHETIC_BLUEPRINT,
  SYNTHETIC_DOCUMENTS,
  SYNTHETIC_EXAM_PAPER,
} from './data/syntheticData';
import { DashboardPage } from './pages/DashboardPage';
import { PaperStudioPage } from './pages/PaperStudioPage';
import { WorkspacePage } from './pages/WorkspacePage';
import { examForgeApi } from './services/api';
import type {
  CourseDocument,
  ExamBlueprint,
  ExamPaper,
  HealthResponse,
  NavRouteId,
  PaperSummary,
  ValidationReportResponse,
} from './types/domain';
import { env } from './config/env';

export function App() {
  const [activeRoute, setActiveRoute] = useState<NavRouteId>('workspace');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthState, setHealthState] = useState<'loading' | 'connected' | 'offline'>('loading');

  const [documents, setDocuments] = useState<CourseDocument[]>(SYNTHETIC_DOCUMENTS);
  const [blueprint, setBlueprint] = useState<ExamBlueprint>(INITIAL_SYNTHETIC_BLUEPRINT);
  const [papers, setPapers] = useState<PaperSummary[]>([]);
  const [paper, setPaper] = useState<ExamPaper>(SYNTHETIC_EXAM_PAPER);
  const [latestReport, setLatestReport] = useState<ValidationReportResponse | null>(null);

  const fetchHealth = useCallback(async () => {
    setHealthState('loading');
    try {
      const result = await examForgeApi.getHealth();
      setHealth(result);
      setHealthState('connected');
    } catch {
      setHealth(null);
      setHealthState('offline');
    }
  }, []);

  const fetchDocuments = useCallback(async () => {
    try {
      const result = await examForgeApi.listDocuments();
      setDocuments(result.items);
    } catch {
      if (env.enableSyntheticFallback) {
        setDocuments(SYNTHETIC_DOCUMENTS);
      } else {
        setDocuments([]);
      }
    }
  }, []);

  const fetchBlueprints = useCallback(async () => {
    try {
      const result = await examForgeApi.listBlueprints();
      if (result.items.length > 0) {
        setBlueprint(result.items[0]);
      }
    } catch {
      // Keep local default blueprint when offline
    }
  }, []);

  const fetchPapers = useCallback(async (preferredPaperId?: string) => {
    try {
      const list = await examForgeApi.listPapers();
      setPapers(list);
      const targetId = preferredPaperId ?? list[0]?.id;
      if (targetId) {
        const detail = await examForgeApi.getPaper(targetId);
        setPaper(detail);
      }
    } catch {
      // Keep local default paper when offline
    }
  }, []);

  useEffect(() => {
    void fetchHealth();
    void fetchDocuments();
    void fetchBlueprints();
    void fetchPapers();
  }, [fetchHealth, fetchDocuments, fetchBlueprints, fetchPapers]);

  const handleRefreshAll = () => {
    void fetchHealth();
    void fetchDocuments();
    void fetchBlueprints();
    void fetchPapers(paper.id);
  };

  const handleSelectPaper = async (paperId: string) => {
    try {
      const detail = await examForgeApi.getPaper(paperId);
      setPaper(detail);
      setLatestReport(null);
    } catch {
      // Keep current paper visible if request fails
    }
  };

  const handlePaperGenerated = async (paperId: string) => {
    await fetchPapers(paperId);
    await fetchHealth();
    setLatestReport(null);
  };

  return (
    <AppShell
      activeRoute={activeRoute}
      onSelectRoute={setActiveRoute}
      health={health}
      healthState={healthState}
      onRefreshHealth={handleRefreshAll}
    >
      {activeRoute === 'dashboard' ? (
        <DashboardPage
          health={health}
          healthState={healthState}
          documents={documents}
          blueprint={blueprint}
          paper={paper}
          onNavigate={setActiveRoute}
        />
      ) : null}

      {activeRoute === 'workspace' ? (
        <WorkspacePage
          documents={documents}
          blueprint={blueprint}
          papers={papers}
          paper={paper}
          onChangeBlueprint={setBlueprint}
          onRefreshDocuments={() => {
            void fetchDocuments();
            void fetchHealth();
          }}
          onSelectPaper={(id) => void handleSelectPaper(id)}
          onPaperGenerated={(paperId) => void handlePaperGenerated(paperId)}
          onOpenPreview={() => setActiveRoute('studio')}
          onExportsChanged={() => void fetchHealth()}
        />
      ) : null}

      {activeRoute === 'studio' ? (
        <PaperStudioPage
          papers={papers}
          paper={paper}
          onSelectPaper={(id) => void handleSelectPaper(id)}
          onChangePaper={setPaper}
          latestReport={latestReport}
          onValidationReport={setLatestReport}
        />
      ) : null}
    </AppShell>
  );
}

export default App;
