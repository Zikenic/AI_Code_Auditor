import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AuditListItem,
  AuditResponse,
  RepositoryConfig,
  fetchAuditDetail,
  fetchAudits,
  fetchRepositories,
  submitFindingFeedback,
  updateRepositoryConfig,
} from './api';

type Tab = 'history' | 'detail' | 'settings';

export function App() {
  const [tab, setTab] = useState<Tab>('history');
  const [audits, setAudits] = useState<AuditListItem[]>([]);
  const [totalAudits, setTotalAudits] = useState(0);
  const [repoFilter, setRepoFilter] = useState('');
  const [debouncedRepoFilter, setDebouncedRepoFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedAudit, setSelectedAudit] = useState<AuditResponse | null>(null);
  const [feedbackNotes, setFeedbackNotes] = useState<Record<string, string>>({});
  const [repositories, setRepositories] = useState<RepositoryConfig[]>([]);
  const [newRepoName, setNewRepoName] = useState('');
  const [newRepoConfig, setNewRepoConfig] = useState<'A' | 'B' | 'C' | 'D'>('D');
  const [loading, setLoading] = useState(false);
  const [loadingRepos, setLoadingRepos] = useState(false);
  const [savingFeedbackId, setSavingFeedbackId] = useState<string | null>(null);
  const [savingRepoId, setSavingRepoId] = useState<string | null>(null);
  const [addingRepo, setAddingRepo] = useState(false);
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
    }, 1000);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedRepoFilter(repoFilter.trim());
    }, 300);
    return () => window.clearTimeout(timer);
  }, [repoFilter]);

  const loadAudits = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAudits({
          repository: debouncedRepoFilter || undefined,
          status: statusFilter || undefined,
          limit: 50,
          signal,
        });
        setAudits(res.items);
        setTotalAudits(res.total);
      } catch (e) {
        if (e instanceof DOMException && e.name === 'AbortError') {
          return;
        }
        setError(e instanceof Error ? e.message : 'Failed to load audits.');
      } finally {
        setLoading(false);
      }
    },
    [debouncedRepoFilter, statusFilter]
  );

  const loadRepositories = useCallback(async () => {
    setLoadingRepos(true);
    setError(null);
    try {
      const data = await fetchRepositories();
      setRepositories(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load repositories.');
    } finally {
      setLoadingRepos(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadAudits(controller.signal);
    return () => controller.abort();
  }, [loadAudits]);

  useEffect(() => {
    if (tab === 'settings') {
      void loadRepositories();
    }
  }, [tab, loadRepositories]);

  async function openAudit(auditId: string) {
    setLoading(true);
    setError(null);
    try {
      const detail = await fetchAuditDetail(auditId);
      setSelectedAudit(detail);
      const initialNotes: Record<string, string> = {};
      detail.findings.forEach((f) => {
        initialNotes[f.id] = f.feedback_note || '';
      });
      setFeedbackNotes(initialNotes);
      setTab('detail');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load audit detail.');
    } finally {
      setLoading(false);
    }
  }

  async function handleFeedback(
    findingId: string,
    status: 'unverified' | 'confirmed' | 'false_positive'
  ) {
    if (!selectedAudit) return;
    setSavingFeedbackId(findingId);
    setError(null);
    try {
      await submitFindingFeedback(findingId, {
        verification_status: status,
        feedback_note: feedbackNotes[findingId] || null,
        feedback_by: 'reviewer-ui',
      });
      const updated = await fetchAuditDetail(selectedAudit.audit_id);
      setSelectedAudit(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to submit feedback.');
    } finally {
      setSavingFeedbackId(null);
    }
  }

  async function handleSaveRepo(repo: RepositoryConfig) {
    setSavingRepoId(repo.id);
    setError(null);
    try {
      await updateRepositoryConfig(repo.full_name, {
        default_configuration: repo.default_configuration,
        config: repo.config,
      });
      await loadRepositories();
      showToast('Config saved');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to update repository config.');
    } finally {
      setSavingRepoId(null);
    }
  }

  async function handleAddRepo(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = newRepoName.trim();
    if (!/^[^/\s]+\/[^/\s]+$/.test(trimmed)) {
      setError('Repository name must be in owner/repo format.');
      return;
    }
    setAddingRepo(true);
    setError(null);
    try {
      await updateRepositoryConfig(trimmed, {
        default_configuration: newRepoConfig,
        config: { min_severity: 'low', include_globs: ['**/*.py'], exclude_globs: ['tests/**'] },
      });
      setNewRepoName('');
      await loadRepositories();
      showToast('Config saved');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to add repository.');
    } finally {
      setAddingRepo(false);
    }
  }

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <h1>AI Code Auditor</h1>
          <span>Automated PR Review, Hybrid SAST+LLM &amp; Reviewer Verification</span>
        </div>
        <nav className="tabs">
          <button
            className={`tab-btn ${tab === 'history' ? 'active' : ''}`}
            onClick={() => setTab('history')}
          >
            Audit History ({totalAudits})
          </button>
          <button
            className={`tab-btn ${tab === 'detail' ? 'active' : ''}`}
            onClick={() => setTab('detail')}
            disabled={!selectedAudit}
          >
            Audit Detail
          </button>
          <button
            className={`tab-btn ${tab === 'settings' ? 'active' : ''}`}
            onClick={() => setTab('settings')}
          >
            Repository Settings
          </button>
        </nav>
      </header>

      <main className="container">
        {error && <div className="error-banner">{error}</div>}

        {tab === 'history' && (
          <section className="card">
            <div className="toolbar">
              <input
                type="text"
                placeholder="Filter by owner/repo..."
                value={repoFilter}
                onChange={(e) => setRepoFilter(e.target.value)}
              />
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                <option value="">All statuses</option>
                <option value="completed">completed</option>
                <option value="running">running</option>
                <option value="pending">pending</option>
                <option value="partial">partial</option>
                <option value="failed">failed</option>
                <option value="superseded">superseded</option>
              </select>
              <button className="btn btn-primary" onClick={() => void loadAudits()} disabled={loading}>
                {loading ? 'Loading...' : 'Refresh'}
              </button>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Audit ID</th>
                    <th>Repository</th>
                    <th>PR</th>
                    <th>Commit</th>
                    <th>Config</th>
                    <th>Status</th>
                    <th>Findings</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {audits.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="muted">
                        No audits recorded yet.
                      </td>
                    </tr>
                  ) : (
                    audits.map((a) => (
                      <tr key={a.audit_id} className="clickable" onClick={() => void openAudit(a.audit_id)}>
                        <td className="mono">{a.audit_id}</td>
                        <td>{a.repository}</td>
                        <td>{a.pr_number ? `#${a.pr_number}` : '-'}</td>
                        <td className="mono">{a.head_commit.slice(0, 8)}</td>
                        <td>
                          <span className="badge badge-cache">Config {a.configuration}</span>
                        </td>
                        <td>
                          <span className={`badge badge-${a.status}`}>{a.status}</span>{' '}
                          {a.cache_hit_from_audit_id && <span className="badge badge-cache">cached</span>}
                          {a.superseded_by_audit_id && (
                            <span className="badge badge-superseded">superseded</span>
                          )}
                        </td>
                        <td>{a.finding_count}</td>
                        <td>{a.duration_seconds !== null ? `${a.duration_seconds.toFixed(2)}s` : '-'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {tab === 'detail' && selectedAudit && (
          <section>
            <div className="card">
              <div className="finding-head">
                <div>
                  <h2 style={{ margin: '0 0 0.25rem 0' }}>
                    {selectedAudit.repository}{' '}
                    {selectedAudit.pr_number ? `PR #${selectedAudit.pr_number}` : ''}
                  </h2>
                  <div className="muted mono">
                    {selectedAudit.audit_id} | commit {selectedAudit.head_commit} | Config{' '}
                    {selectedAudit.configuration}
                  </div>
                </div>
                <div className="finding-meta">
                  <span className={`badge badge-${selectedAudit.status}`}>{selectedAudit.status}</span>
                  {selectedAudit.cache_hit_from_audit_id && (
                    <span className="badge badge-cache">
                      cache hit from {selectedAudit.cache_hit_from_audit_id}
                    </span>
                  )}
                  <button className="btn" onClick={() => setTab('history')}>
                    Back to History
                  </button>
                </div>
              </div>
              {selectedAudit.error_message && (
                <div className="error-banner" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
                  {selectedAudit.error_message}
                </div>
              )}
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0 }}>Findings ({selectedAudit.findings.length})</h3>
              {selectedAudit.findings.length === 0 ? (
                <p className="muted">No vulnerabilities or logic defects reported in this scan.</p>
              ) : (
                selectedAudit.findings.map((f) => (
                  <div key={f.id} className="finding-card">
                    <div className="finding-head">
                      <div>
                        <strong>{f.title}</strong>
                        <div className="mono muted">
                          {f.file_path}:{f.start_line ?? 1}
                          {f.end_line && f.end_line !== f.start_line ? `-${f.end_line}` : ''} ({f.tool_name} /{' '}
                          {f.detection_layer})
                        </div>
                      </div>
                      <div className="finding-meta">
                        <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                        <span className="badge badge-cache">{f.primary_cwe}</span>
                        <span className={`badge badge-${f.verification_status}`}>
                          {f.verification_status}
                        </span>
                      </div>
                    </div>

                    <p style={{ margin: '0.5rem 0' }}>{f.description}</p>
                    {f.suggestion && (
                      <p className="muted" style={{ margin: '0.25rem 0' }}>
                        <strong>Suggestion:</strong> {f.suggestion}
                      </p>
                    )}

                    <div className="feedback-row">
                      <input
                        type="text"
                        placeholder="Optional reviewer note..."
                        style={{ flex: 1, minWidth: '200px' }}
                        value={feedbackNotes[f.id] ?? ''}
                        onChange={(e) =>
                          setFeedbackNotes((prev) => ({ ...prev, [f.id]: e.target.value }))
                        }
                      />
                      <button
                        className="btn btn-confirm"
                        disabled={savingFeedbackId === f.id}
                        onClick={() => void handleFeedback(f.id, 'confirmed')}
                      >
                        {savingFeedbackId === f.id ? 'Saving...' : 'Confirm'}
                      </button>
                      <button
                        className="btn btn-fp"
                        disabled={savingFeedbackId === f.id}
                        onClick={() => void handleFeedback(f.id, 'false_positive')}
                      >
                        Mark False Positive
                      </button>
                      <button
                        className="btn"
                        disabled={savingFeedbackId === f.id}
                        onClick={() => void handleFeedback(f.id, 'unverified')}
                      >
                        Reset
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>
        )}

        {tab === 'settings' && (
          <section>
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Register or Configure Repository</h3>
              <form className="toolbar" onSubmit={(e) => void handleAddRepo(e)}>
                <input
                  type="text"
                  placeholder="owner/repo"
                  value={newRepoName}
                  onChange={(e) => setNewRepoName(e.target.value)}
                />
                <select
                  value={newRepoConfig}
                  onChange={(e) => setNewRepoConfig(e.target.value as 'A' | 'B' | 'C' | 'D')}
                >
                  <option value="A">Config A (Static)</option>
                  <option value="B">Config B (Direct LLM)</option>
                  <option value="C">Config C (Hybrid Triage)</option>
                  <option value="D">Config D (Hybrid + Repo Context)</option>
                </select>
                <button className="btn btn-primary" type="submit" disabled={addingRepo}>
                  {addingRepo ? 'Adding...' : 'Add / Update'}
                </button>
              </form>
            </div>

            {loadingRepos && <div className="card muted">Loading repository configurations...</div>}

            {!loadingRepos && repositories.length === 0 && (
              <div className="card muted">
                No repositories registered yet. Add an owner/repo above or trigger a webhook scan.
              </div>
            )}

            {repositories.map((repo, idx) => (
              <div key={repo.id} className="card">
                <div className="finding-head" style={{ marginBottom: '0.75rem' }}>
                  <strong>{repo.full_name}</strong>
                  <button
                    className="btn btn-primary"
                    disabled={savingRepoId === repo.id}
                    onClick={() => void handleSaveRepo(repo)}
                  >
                    {savingRepoId === repo.id ? 'Saving...' : 'Save Settings'}
                  </button>
                </div>
                <div className="form-grid">
                  <div className="form-field">
                    <label>Default Configuration</label>
                    <select
                      value={repo.default_configuration}
                      onChange={(e) => {
                        const val = e.target.value as 'A' | 'B' | 'C' | 'D';
                        setRepositories((prev) =>
                          prev.map((r, i) => (i === idx ? { ...r, default_configuration: val } : r))
                        );
                      }}
                    >
                      <option value="A">Config A</option>
                      <option value="B">Config B</option>
                      <option value="C">Config C</option>
                      <option value="D">Config D</option>
                    </select>
                  </div>

                  <div className="form-field">
                    <label>Minimum Severity</label>
                    <select
                      value={String(repo.config.min_severity || 'low')}
                      onChange={(e) => {
                        const val = e.target.value;
                        setRepositories((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, config: { ...r.config, min_severity: val } } : r
                          )
                        );
                      }}
                    >
                      <option value="low">low</option>
                      <option value="medium">medium</option>
                      <option value="high">high</option>
                      <option value="critical">critical</option>
                    </select>
                  </div>

                  <div className="form-field">
                    <label>Max API Cost (USD)</label>
                    <input
                      type="number"
                      step="0.1"
                      value={Number(repo.config.max_api_cost_usd ?? 2.0)}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        setRepositories((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, config: { ...r.config, max_api_cost_usd: val } } : r
                          )
                        );
                      }}
                    />
                  </div>

                  <div className="form-field">
                    <label>Include Globs (comma-separated)</label>
                    <input
                      type="text"
                      value={(repo.config.include_globs || ['**/*.py']).join(', ')}
                      onChange={(e) => {
                        const globs = e.target.value
                          .split(',')
                          .map((s) => s.trim())
                          .filter(Boolean);
                        setRepositories((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, config: { ...r.config, include_globs: globs } } : r
                          )
                        );
                      }}
                    />
                  </div>

                  <div className="form-field">
                    <label>Exclude Globs (comma-separated)</label>
                    <input
                      type="text"
                      value={(repo.config.exclude_globs || ['tests/**']).join(', ')}
                      onChange={(e) => {
                        const globs = e.target.value
                          .split(',')
                          .map((s) => s.trim())
                          .filter(Boolean);
                        setRepositories((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, config: { ...r.config, exclude_globs: globs } } : r
                          )
                        );
                      }}
                    />
                  </div>
                </div>
              </div>
            ))}
          </section>
        )}
      </main>
      {toastMessage && (
        <div className="toast-success" role="status">
          {toastMessage}
        </div>
      )}
    </div>
  );
}
