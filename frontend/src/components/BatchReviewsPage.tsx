import { useCallback, useEffect, useState } from 'react';
import { fetchBatchDetail, fetchBatches, resumePausedBatch, retryFailedBatch, retrySingleBatchAudit } from '../api';
import { BatchRecord } from '../types';

interface BatchReviewsPageProps {
  initialBatchId: string | null;
  onOpenAudit: (auditId: string) => void;
  showToast: (msg: string) => void;
}

export function BatchReviewsPage({ initialBatchId, onOpenAudit, showToast }: BatchReviewsPageProps) {
  const [batches, setBatches] = useState<BatchRecord[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<BatchRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [retryingAuditId, setRetryingAuditId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBatches(25, 0);
      setBatches(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load batch reviews.');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDetail = useCallback(async (batchId: string) => {
    try {
      const detail = await fetchBatchDetail(batchId);
      setSelectedBatch(detail);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load batch details.');
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (initialBatchId) {
      void loadDetail(initialBatchId);
    }
  }, [initialBatchId, loadDetail]);

  // Auto-refresh while any batch or selected batch is active
  const hasActive =
    batches.some((b) => b.status === 'pending' || b.status === 'running') ||
    selectedBatch?.status === 'pending' ||
    selectedBatch?.status === 'running';

  useEffect(() => {
    if (!hasActive) return;
    const timer = window.setInterval(() => {
      void loadList();
      if (selectedBatch) {
        void loadDetail(selectedBatch.batch_id);
      }
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hasActive, loadList, loadDetail, selectedBatch]);

  async function handleRetryFailed(batchId: string) {
    setRetrying(true);
    setError(null);
    try {
      const updated = await retryFailedBatch(batchId);
      setSelectedBatch(updated);
      showToast('Retrying failed audits in batch');
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to retry batch jobs.');
    } finally {
      setRetrying(false);
    }
  }

  async function handleRetrySingle(batchId: string, auditId: string) {
    setRetryingAuditId(auditId);
    setError(null);
    try {
      const updated = await retrySingleBatchAudit(batchId, auditId);
      setSelectedBatch(updated);
      showToast(`Retrying audit ${auditId}`);
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to retry audit.');
    } finally {
      setRetryingAuditId(null);
    }
  }

  async function handleResumeBatch(batchId: string) {
    setRetrying(true);
    setError(null);
    try {
      const updated = await resumePausedBatch(batchId);
      setSelectedBatch(updated);
      showToast(`Resumed batch ${batchId}`);
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to resume batch.');
    } finally {
      setRetrying(false);
    }
  }

  function renderProgressBar(b: BatchRecord) {
    const total = Math.max(1, b.total_count);
    return (
      <div className="progress-track" title={`${b.completed_count + b.partial_count}/${b.total_count} finished`}>
        <div className="progress-seg completed" style={{ width: `${(b.completed_count / total) * 100}%` }} />
        <div className="progress-seg partial" style={{ width: `${(b.partial_count / total) * 100}%` }} />
        <div className="progress-seg running" style={{ width: `${(b.running_count / total) * 100}%` }} />
        <div className="progress-seg failed" style={{ width: `${(b.failed_count / total) * 100}%` }} />
      </div>
    );
  }

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="finding-head" style={{ marginBottom: '0.7rem' }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            Batch Review Runs ({batches.length})
          </h3>
          <button className="btn btn-sm" onClick={() => void loadList()} disabled={loading}>
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>

        {batches.length === 0 ? (
          <div className="empty-state">
            No batch review runs yet. Use the <strong>Pull Requests</strong> tab to fetch and review PRs in bulk.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Batch ID</th>
                  <th>Repository</th>
                  <th>Config</th>
                  <th>Status</th>
                  <th style={{ minWidth: '140px' }}>Progress</th>
                  <th>Counts</th>
                  <th>Est. / Actual Cost</th>
                </tr>
              </thead>
              <tbody>
                {batches.map((b) => (
                  <tr
                    key={b.batch_id}
                    className="clickable"
                    onClick={() => void loadDetail(b.batch_id)}
                  >
                    <td className="mono">{b.batch_id}</td>
                    <td>{b.repository}</td>
                    <td>
                      <span className="badge badge-config">Config {b.configuration}</span>
                    </td>
                    <td>
                      <span className={`badge badge-${b.status}`}>{b.status}</span>
                    </td>
                    <td>{renderProgressBar(b)}</td>
                    <td className="muted">
                      {b.completed_count} ok / {b.failed_count} fail / {b.pending_count + b.running_count} active
                      {b.skipped_count > 0 ? ` / ${b.skipped_count} skip` : ''}
                    </td>
                    <td className="mono nowrap">
                      ${b.estimated_cost_usd.toFixed(4)} / ${b.actual_cost_usd.toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedBatch && (
        <div className="card">
          <div className="finding-head" style={{ marginBottom: '0.75rem' }}>
            <div>
              <h3 className="card-title" style={{ margin: 0 }}>
                Batch Detail: <span className="mono">{selectedBatch.batch_id}</span>
              </h3>
              <div className="muted">
                {selectedBatch.repository} &middot; Config {selectedBatch.configuration} &middot; Concurrency:{' '}
                {selectedBatch.max_concurrency} &middot; GitHub comments:{' '}
                {selectedBatch.publish_github_comments ? 'enabled' : 'disabled'}
              </div>
            </div>
            <div className="finding-meta">
              <span className={`badge badge-${selectedBatch.status}`}>{selectedBatch.status}</span>
              {selectedBatch.status === 'paused' && selectedBatch.pending_count > 0 && (
                <button
                  className="btn btn-primary btn-sm"
                  disabled={retrying}
                  onClick={() => void handleResumeBatch(selectedBatch.batch_id)}
                >
                  {retrying ? 'Resuming...' : `Resume Pending (${selectedBatch.pending_count})`}
                </button>
              )}
              {selectedBatch.failed_count > 0 && (
                <button
                  className="btn btn-primary btn-sm"
                  disabled={retrying}
                  onClick={() => void handleRetryFailed(selectedBatch.batch_id)}
                >
                  {retrying ? 'Retrying...' : `Retry Failed (${selectedBatch.failed_count})`}
                </button>
              )}
              <button className="btn btn-sm" onClick={() => setSelectedBatch(null)}>
                Close
              </button>
            </div>
          </div>

          <div className="kv-grid" style={{ marginBottom: '0.85rem' }}>
            <div className="kv-item">
              <div className="kv-label">Completed / Partial</div>
              <div className="kv-val">
                {selectedBatch.completed_count} / {selectedBatch.partial_count}
              </div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Running / Pending</div>
              <div className="kv-val">
                {selectedBatch.running_count} / {selectedBatch.pending_count}
              </div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Failed / Skipped</div>
              <div className="kv-val">
                {selectedBatch.failed_count} / {selectedBatch.skipped_count}
              </div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Estimated Cost</div>
              <div className="kv-val mono">${selectedBatch.estimated_cost_usd.toFixed(4)}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Reserved (In-Flight)</div>
              <div className="kv-val mono">${selectedBatch.reserved_cost_usd.toFixed(4)}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Actual Cost</div>
              <div className="kv-val mono">${selectedBatch.actual_cost_usd.toFixed(4)}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Unknown Cost</div>
              <div className="kv-val mono">${selectedBatch.unknown_cost_usd.toFixed(4)}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Remaining Budget</div>
              <div className="kv-val mono">
                {selectedBatch.remaining_budget_usd !== null
                  ? `$${selectedBatch.remaining_budget_usd.toFixed(4)}`
                  : 'N/A'}
              </div>
            </div>
          </div>

          {selectedBatch.audits.length === 0 ? (
            <div className="empty-state">All selected PRs were skipped as duplicates.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>PR</th>
                    <th>Title</th>
                    <th>Commit</th>
                    <th>Status</th>
                    <th>Findings</th>
                    <th>Tokens / Actual Cost</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedBatch.audits.map((a) => (
                    <tr key={a.audit_id}>
                      <td className="mono">{a.pr_number ? `#${a.pr_number}` : '-'}</td>
                      <td>
                        <div>{a.title || a.audit_id}</div>
                        {a.error_message && (
                          <div style={{ color: 'var(--danger)', fontSize: '0.77rem' }}>{a.error_message}</div>
                        )}
                        {a.guardrail_warnings.length > 0 && (
                          <div style={{ color: 'var(--warn)', fontSize: '0.75rem' }}>
                            {a.guardrail_warnings.join(' ')}
                          </div>
                        )}
                      </td>
                      <td className="mono">{a.head_commit.slice(0, 8)}</td>
                      <td>
                        <span className={`badge badge-${a.status}`}>{a.status}</span>
                      </td>
                      <td>{a.finding_count}</td>
                      <td className="mono">
                        {a.total_tokens.toLocaleString()} / ${a.actual_cost_usd.toFixed(4)}
                        {a.unknown_cost_usd > 0 && (
                          <div style={{ color: 'var(--warn)', fontSize: '0.73rem' }}>
                            +${a.unknown_cost_usd.toFixed(4)} unknown
                          </div>
                        )}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <button className="btn btn-sm" onClick={() => onOpenAudit(a.audit_id)}>
                            Inspect
                          </button>
                          {a.status === 'failed' && (
                            <button
                              className="btn btn-primary btn-sm"
                              disabled={retryingAuditId === a.audit_id || retrying}
                              onClick={() => void handleRetrySingle(selectedBatch.batch_id, a.audit_id)}
                            >
                              {retryingAuditId === a.audit_id ? 'Retrying...' : 'Retry'}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
