import { useCallback, useEffect, useState } from 'react';
import { fetchAudits } from '../api';
import { AuditListItem } from '../types';

interface AuditHistoryPageProps {
  onOpenAudit: (auditId: string) => void;
  onTotalChange: (total: number) => void;
}

const PAGE_SIZE = 20;

export function AuditHistoryPage({ onOpenAudit, onTotalChange }: AuditHistoryPageProps) {
  const [audits, setAudits] = useState<AuditListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [repoFilter, setRepoFilter] = useState('');
  const [debouncedRepo, setDebouncedRepo] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [configFilter, setConfigFilter] = useState('');
  const [sortBy, setSortBy] = useState<'created_at' | 'duration_seconds' | 'status' | 'configuration'>('created_at');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => {
      setDebouncedRepo(repoFilter.trim());
      setPage(0);
    }, 300);
    return () => window.clearTimeout(t);
  }, [repoFilter]);

  const loadAudits = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAudits({
          repository: debouncedRepo || undefined,
          status: statusFilter || undefined,
          configuration: configFilter || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
          signal,
        });
        setAudits(res.items);
        setTotal(res.total);
        onTotalChange(res.total);
      } catch (e) {
        if (e instanceof DOMException && e.name === 'AbortError') return;
        setError(e instanceof Error ? e.message : 'Failed to load audits.');
      } finally {
        setLoading(false);
      }
    },
    [debouncedRepo, statusFilter, configFilter, sortBy, sortOrder, page, onTotalChange]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadAudits(controller.signal);
    return () => controller.abort();
  }, [loadAudits]);

  // Automatic progress polling while any displayed audit is pending or running
  const hasActive = audits.some((a) => a.status === 'pending' || a.status === 'running');
  useEffect(() => {
    if (!hasActive) return;
    const timer = window.setInterval(() => {
      void loadAudits();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hasActive, loadAudits]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <section className="card">
      {error && <div className="alert alert-error">{error}</div>}

      <div className="toolbar">
        <input
          type="text"
          placeholder="Filter by owner/repo..."
          value={repoFilter}
          onChange={(e) => setRepoFilter(e.target.value)}
          style={{ minWidth: '200px', flex: '1' }}
        />
        <select
          value={configFilter}
          onChange={(e) => {
            setConfigFilter(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All configs</option>
          <option value="A">Config A</option>
          <option value="B">Config B</option>
          <option value="C">Config C</option>
          <option value="D">Config D</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All statuses</option>
          <option value="completed">completed</option>
          <option value="running">running</option>
          <option value="pending">pending</option>
          <option value="partial">partial</option>
          <option value="failed">failed</option>
          <option value="superseded">superseded</option>
        </select>
        <select
          value={`${sortBy}:${sortOrder}`}
          onChange={(e) => {
            const [col, ord] = e.target.value.split(':') as [typeof sortBy, typeof sortOrder];
            setSortBy(col);
            setSortOrder(ord);
            setPage(0);
          }}
        >
          <option value="created_at:desc">Newest first</option>
          <option value="created_at:asc">Oldest first</option>
          <option value="duration_seconds:desc">Longest duration</option>
          <option value="status:asc">Status (A–Z)</option>
          <option value="configuration:asc">Config (A–D)</option>
        </select>
        <button className="btn btn-primary" onClick={() => void loadAudits()} disabled={loading}>
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {hasActive && (
        <div className="alert alert-info" style={{ marginBottom: '0.75rem' }}>
          Auto-refreshing every 3 seconds while active jobs are pending or running.
        </div>
      )}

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
                <td colSpan={8} className="empty-state">
                  No audits match the current filters.
                </td>
              </tr>
            ) : (
              audits.map((a) => (
                <tr key={a.audit_id} className="clickable" onClick={() => onOpenAudit(a.audit_id)}>
                  <td className="mono nowrap">{a.audit_id}</td>
                  <td>{a.repository}</td>
                  <td>{a.pr_number ? `#${a.pr_number}` : '-'}</td>
                  <td className="mono">{a.head_commit.slice(0, 8)}</td>
                  <td>
                    <span className="badge badge-config">Config {a.configuration}</span>
                  </td>
                  <td>
                    <span className={`badge badge-${a.status}`}>{a.status}</span>{' '}
                    {a.batch_id && <span className="badge badge-batch">batch</span>}{' '}
                    {a.cache_hit_from_audit_id && <span className="badge badge-cache">cached</span>}{' '}
                    {a.superseded_by_audit_id && <span className="badge badge-superseded">superseded</span>}
                  </td>
                  <td>{a.finding_count}</td>
                  <td>{a.duration_seconds !== null ? `${a.duration_seconds.toFixed(2)}s` : '-'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <span>
          Showing {total === 0 ? 0 : page * PAGE_SIZE + 1}–{Math.min(total, (page + 1) * PAGE_SIZE)} of {total}
        </span>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <button className="btn btn-sm" disabled={page === 0 || loading} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span>
            Page {page + 1} / {totalPages}
          </span>
          <button
            className="btn btn-sm"
            disabled={page + 1 >= totalPages || loading}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </section>
  );
}
