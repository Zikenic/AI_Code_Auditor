import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchAuditDetail } from './api';
import { AuditDetailPage } from './components/AuditDetailPage';
import { AuditHistoryPage } from './components/AuditHistoryPage';
import { BatchReviewsPage } from './components/BatchReviewsPage';
import { OverviewPage } from './components/OverviewPage';
import { PullRequestsPage } from './components/PullRequestsPage';
import { SettingsPage } from './components/SettingsPage';
import { AuditResponse, NavTab } from './types';

const PAGE_META: Record<NavTab, { title: string; subtitle: string }> = {
  overview: {
    title: 'Overview',
    subtitle: 'Live repository audit status, findings severity, feedback, and AI consumption',
  },
  pulls: {
    title: 'Pull Requests',
    subtitle: 'Manual, webhook-independent GitHub PR discovery and bulk audit submission',
  },
  batches: {
    title: 'Batch Reviews',
    subtitle: 'Monitor bulk review progress, shared budgets, and retry failed jobs',
  },
  history: {
    title: 'Audit History',
    subtitle: 'Search, filter, sort, and monitor all individual and batch audit records',
  },
  detail: {
    title: 'Audit Details',
    subtitle: 'Inspect findings, AI guardrails, token cost, and submit human verification feedback',
  },
  settings: {
    title: 'Settings',
    subtitle: 'Repository audit policies and non-secret runtime guardrail configuration',
  },
};

export function App() {
  const [tab, setTab] = useState<NavTab>('overview');
  const [totalAudits, setTotalAudits] = useState<number | null>(null);
  const [selectedAudit, setSelectedAudit] = useState<AuditResponse | null>(null);
  const [activeBatchId, setActiveBatchId] = useState<string | null>(null);
  const [overviewRefreshKey, setOverviewRefreshKey] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    };
  }, []);

  const showToast = useCallback((message: string) => {
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    setToastMessage(message);
    toastTimerRef.current = window.setTimeout(() => {
      setToastMessage(null);
      toastTimerRef.current = null;
    }, 2600);
  }, []);

  const openAudit = useCallback(async (auditId: string) => {
    setError(null);
    try {
      const detail = await fetchAuditDetail(auditId);
      setSelectedAudit(detail);
      setTab('detail');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load audit details.');
    }
  }, []);

  const handleBatchCreated = useCallback((batchId: string) => {
    setActiveBatchId(batchId);
    setOverviewRefreshKey((k) => k + 1);
    setTab('batches');
  }, []);

  const meta = PAGE_META[tab];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">AI Code Auditor</div>
          <div className="brand-sub">Hybrid SAST + LLM Review</div>
        </div>

        <nav className="nav-list" aria-label="Primary navigation">
          <button className={`nav-item ${tab === 'overview' ? 'active' : ''}`} onClick={() => setTab('overview')}>
            <span>Overview</span>
          </button>
          <button className={`nav-item ${tab === 'pulls' ? 'active' : ''}`} onClick={() => setTab('pulls')}>
            <span>Pull Requests</span>
          </button>
          <button className={`nav-item ${tab === 'batches' ? 'active' : ''}`} onClick={() => setTab('batches')}>
            <span>Batch Reviews</span>
          </button>
          <button className={`nav-item ${tab === 'history' ? 'active' : ''}`} onClick={() => setTab('history')}>
            <span>Audit History</span>
            {totalAudits !== null && <span className="nav-count">{totalAudits}</span>}
          </button>
          <button
            className={`nav-item ${tab === 'detail' ? 'active' : ''}`}
            disabled={!selectedAudit}
            onClick={() => setTab('detail')}
          >
            <span>Audit Details</span>
          </button>
          <button className={`nav-item ${tab === 'settings' ? 'active' : ''}`} onClick={() => setTab('settings')}>
            <span>Settings</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          Thesis Project (Đồ án 1)
          <br />
          Configs A / B / C / D
        </div>
      </aside>

      <div className="main-area">
        <header className="page-header">
          <div>
            <h1 className="page-title">{meta.title}</h1>
            <div className="page-subtitle">{meta.subtitle}</div>
          </div>
          {tab === 'overview' && (
            <button className="btn btn-sm" onClick={() => setOverviewRefreshKey((k) => k + 1)}>
              Refresh
            </button>
          )}
        </header>

        <main className="container">
          {error && <div className="alert alert-error">{error}</div>}

          {tab === 'overview' && (
            <OverviewPage
              onOpenAudit={(id) => void openAudit(id)}
              onNavigate={(next) => setTab(next)}
              refreshKey={overviewRefreshKey}
            />
          )}

          {tab === 'pulls' && (
            <PullRequestsPage onBatchCreated={handleBatchCreated} showToast={showToast} />
          )}

          {tab === 'batches' && (
            <BatchReviewsPage
              initialBatchId={activeBatchId}
              onOpenAudit={(id) => void openAudit(id)}
              showToast={showToast}
            />
          )}

          {tab === 'history' && (
            <AuditHistoryPage
              onOpenAudit={(id) => void openAudit(id)}
              onTotalChange={setTotalAudits}
            />
          )}

          {tab === 'detail' && selectedAudit && (
            <AuditDetailPage
              audit={selectedAudit}
              onAuditUpdated={(updated) => {
                setSelectedAudit(updated);
                setOverviewRefreshKey((k) => k + 1);
              }}
              onBack={() => setTab('history')}
              showToast={showToast}
            />
          )}

          {tab === 'settings' && <SettingsPage showToast={showToast} />}
        </main>
      </div>

      {toastMessage && (
        <div className="toast" role="status">
          {toastMessage}
        </div>
      )}
    </div>
  );
}
