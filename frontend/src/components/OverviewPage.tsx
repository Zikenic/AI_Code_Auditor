import { useEffect, useState } from 'react';
import { fetchOverview } from '../api';
import { OverviewStats } from '../types';

interface OverviewPageProps {
  onOpenAudit: (auditId: string) => void;
  onNavigate: (tab: 'pulls' | 'batches' | 'history') => void;
  refreshKey: number;
}

export function OverviewPage({ onOpenAudit, onNavigate, refreshKey }: OverviewPageProps) {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetchOverview()
      .then((data) => {
        if (active) setStats(data);
      })
      .catch((e) => {
        if (active) setError(e instanceof Error ? e.message : 'Failed to load overview.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [refreshKey]);

  if (loading && !stats) {
    return <div className="card muted">Loading overview metrics...</div>;
  }

  if (error) {
    return <div className="alert alert-error">{error}</div>;
  }

  if (!stats) {
    return <div className="card empty-state">No overview data available.</div>;
  }

  const maxSev = Math.max(
    1,
    stats.findings_by_severity.critical,
    stats.findings_by_severity.high,
    stats.findings_by_severity.medium,
    stats.findings_by_severity.low
  );
  const totalFeedback = Math.max(
    1,
    stats.feedback_stats.confirmed + stats.feedback_stats.false_positive + stats.feedback_stats.unverified
  );

  return (
    <div>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Audits</div>
          <div className="kpi-value">{stats.total_audits}</div>
          <div className="kpi-sub">{stats.total_batches} batch review(s)</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Completed</div>
          <div className="kpi-value" style={{ color: 'var(--success)' }}>
            {stats.completed_audits}
          </div>
          <div className="kpi-sub">{stats.partial_audits} partial</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Queue</div>
          <div className="kpi-value" style={{ color: 'var(--warn)' }}>
            {stats.running_audits + stats.pending_audits}
          </div>
          <div className="kpi-sub">
            {stats.running_audits} running, {stats.pending_audits} pending
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Failed</div>
          <div className="kpi-value" style={{ color: 'var(--danger)' }}>
            {stats.failed_audits}
          </div>
          <div className="kpi-sub">{stats.superseded_audits} superseded</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Findings</div>
          <div className="kpi-value">{stats.total_findings}</div>
          <div className="kpi-sub">
            {stats.findings_by_layer.deterministic_static ?? 0} static /{' '}
            {stats.findings_by_layer.heuristic_llm ?? 0} LLM
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">AI Usage Cost</div>
          <div className="kpi-value">
            {stats.usage.audits_with_usage > 0
              ? `$${stats.usage.total_actual_cost_usd.toFixed(4)}`
              : 'N/A'}
          </div>
          <div className="kpi-sub">
            {stats.usage.audits_with_usage > 0
              ? `${stats.usage.total_tokens.toLocaleString()} tokens (${stats.usage.audits_with_usage} runs)`
              : 'No metered LLM runs recorded yet'}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Findings by Severity</h3>
          {(['critical', 'high', 'medium', 'low'] as const).map((sev) => {
            const count = stats.findings_by_severity[sev];
            return (
              <div key={sev} className="bar-row">
                <span style={{ textTransform: 'capitalize' }}>{sev}</span>
                <div className="bar-track">
                  <div className={`bar-fill ${sev}`} style={{ width: `${(count / maxSev) * 100}%` }} />
                </div>
                <span className="mono" style={{ textAlign: 'right' }}>
                  {count}
                </span>
              </div>
            );
          })}
        </div>

        <div className="card">
          <h3 className="card-title">Human Verification Feedback</h3>
          <div className="bar-row">
            <span>Confirmed</span>
            <div className="bar-track">
              <div
                className="bar-fill confirmed"
                style={{ width: `${(stats.feedback_stats.confirmed / totalFeedback) * 100}%` }}
              />
            </div>
            <span className="mono" style={{ textAlign: 'right' }}>
              {stats.feedback_stats.confirmed}
            </span>
          </div>
          <div className="bar-row">
            <span>False Pos.</span>
            <div className="bar-track">
              <div
                className="bar-fill fp"
                style={{ width: `${(stats.feedback_stats.false_positive / totalFeedback) * 100}%` }}
              />
            </div>
            <span className="mono" style={{ textAlign: 'right' }}>
              {stats.feedback_stats.false_positive}
            </span>
          </div>
          <div className="bar-row">
            <span>Unverified</span>
            <div className="bar-track">
              <div
                className="bar-fill unverified"
                style={{ width: `${(stats.feedback_stats.unverified / totalFeedback) * 100}%` }}
              />
            </div>
            <span className="mono" style={{ textAlign: 'right' }}>
              {stats.feedback_stats.unverified}
            </span>
          </div>
          <p className="muted" style={{ margin: '0.65rem 0 0' }}>
            All AI findings remain subject to human review before external publication.
          </p>
        </div>
      </div>

      <div className="card">
        <div className="finding-head" style={{ marginBottom: '0.6rem' }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            Recent Activity
          </h3>
          <div className="finding-meta">
            <button className="btn btn-sm" onClick={() => onNavigate('pulls')}>
              Fetch Pull Requests
            </button>
            <button className="btn btn-sm" onClick={() => onNavigate('batches')}>
              Batch Reviews
            </button>
            <button className="btn btn-sm" onClick={() => onNavigate('history')}>
              View All Audits
            </button>
          </div>
        </div>
        {stats.recent_activity.length === 0 ? (
          <div className="empty-state">
            No audits recorded yet. Fetch open pull requests or configure a webhook to start reviewing.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Audit ID</th>
                  <th>Repository</th>
                  <th>PR</th>
                  <th>Config</th>
                  <th>Status</th>
                  <th>Findings</th>
                  <th>Duration</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_activity.map((item) => (
                  <tr key={item.audit_id} className="clickable" onClick={() => onOpenAudit(item.audit_id)}>
                    <td className="mono nowrap">{item.audit_id}</td>
                    <td>{item.repository}</td>
                    <td>{item.pr_number ? `#${item.pr_number}` : '-'}</td>
                    <td>
                      <span className="badge badge-config">Config {item.configuration}</span>
                    </td>
                    <td>
                      <span className={`badge badge-${item.status}`}>{item.status}</span>
                      {item.batch_id && (
                        <>
                          {' '}
                          <span className="badge badge-batch">batch</span>
                        </>
                      )}
                    </td>
                    <td>{item.finding_count}</td>
                    <td>{item.duration_seconds !== null ? `${item.duration_seconds.toFixed(2)}s` : '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
