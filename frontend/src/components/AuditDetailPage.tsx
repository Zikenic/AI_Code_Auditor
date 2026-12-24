import { useState } from 'react';
import { fetchAuditDetail, publishAuditFeedback, submitFindingFeedback } from '../api';
import { AuditResponse } from '../types';

interface AuditDetailPageProps {
  audit: AuditResponse;
  onAuditUpdated: (updated: AuditResponse) => void;
  onBack: () => void;
  showToast: (msg: string) => void;
}

interface GuardrailMeta {
  response_status?: string;
  accepted_count?: number;
  rejected_count?: number;
  duplicates_removed?: number;
  redactions_total?: number;
  input_truncated?: boolean;
  warnings?: string[];
  rejected_findings?: Array<{
    file_path?: string;
    start_line?: number | null;
    title?: string;
    reason?: string;
  }>;
  skipped_files?: Array<{ file_path: string; reason: string }>;
}

interface UsageMeta {
  prompt_tokens?: number;
  completion_tokens?: number;
  total_tokens?: number;
  estimated_cost_usd?: number;
  actual_cost_usd?: number;
  model_id?: string;
}

export function AuditDetailPage({ audit, onAuditUpdated, onBack, showToast }: AuditDetailPageProps) {
  const [feedbackNotes, setFeedbackNotes] = useState<Record<string, string>>(() => {
    const initial: Record<string, string> = {};
    audit.findings.forEach((f) => {
      initial[f.id] = f.feedback_note || '';
    });
    return initial;
  });
  const [savingId, setSavingId] = useState<string | null>(null);
  const [publishing, setPublishing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const prov = audit.provenance || {};
  const usage = (prov.usage as UsageMeta) || null;
  const guardrails = (prov.guardrails as GuardrailMeta) || null;
  const feedbackState = (prov.feedback as { status?: string; comment_id?: number; error?: string }) || null;

  async function handleFeedback(findingId: string, status: 'unverified' | 'confirmed' | 'false_positive') {
    setSavingId(findingId);
    setError(null);
    try {
      await submitFindingFeedback(findingId, {
        verification_status: status,
        feedback_note: feedbackNotes[findingId] || null,
        feedback_by: 'reviewer-ui',
      });
      const updated = await fetchAuditDetail(audit.audit_id);
      onAuditUpdated(updated);
      showToast(`Finding marked ${status.replace('_', ' ')}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to save feedback.');
    } finally {
      setSavingId(null);
    }
  }

  async function handleApprovePublish() {
    if (!window.confirm('Approve and publish this audit summary as a GitHub PR comment?')) return;
    setPublishing(true);
    setError(null);
    try {
      const res = await publishAuditFeedback(audit.audit_id);
      if (res.status === 'published' || res.status === 'updated') {
        showToast(`Feedback ${res.status} to GitHub PR`);
      } else {
        setError(res.error || res.message || `Publication returned status: ${res.status}`);
      }
      const updated = await fetchAuditDetail(audit.audit_id);
      onAuditUpdated(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to publish feedback.');
    } finally {
      setPublishing(false);
    }
  }

  return (
    <section>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="finding-head">
          <div>
            <h2 style={{ margin: '0 0 0.2rem 0', fontSize: '1.15rem' }}>
              {audit.repository} {audit.pr_number ? `PR #${audit.pr_number}` : ''}
            </h2>
            <div className="muted mono">
              {audit.audit_id} | head {audit.head_commit.slice(0, 12)} | Config {audit.configuration}
              {audit.batch_id ? ` | batch ${audit.batch_id}` : ''}
            </div>
          </div>
          <div className="finding-meta">
            <span className={`badge badge-${audit.status}`}>{audit.status}</span>
            {audit.cache_hit_from_audit_id && <span className="badge badge-cache">cached</span>}
            {audit.pr_number && (
              <button className="btn btn-sm" disabled={publishing} onClick={() => void handleApprovePublish()}>
                {publishing ? 'Publishing...' : 'Approve & Publish to GitHub'}
              </button>
            )}
            <button className="btn btn-sm" onClick={onBack}>
              Back
            </button>
          </div>
        </div>

        {audit.error_message && (
          <div className="alert alert-error" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
            {audit.error_message}
          </div>
        )}

        <div className="kv-grid" style={{ marginTop: '0.85rem' }}>
          <div className="kv-item">
            <div className="kv-label">Duration</div>
            <div className="kv-val">{audit.duration_seconds !== null ? `${audit.duration_seconds.toFixed(2)}s` : '-'}</div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Tokens (In / Out)</div>
            <div className="kv-val mono">
              {usage
                ? `${(usage.prompt_tokens ?? 0).toLocaleString()} / ${(usage.completion_tokens ?? 0).toLocaleString()}`
                : 'N/A'}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Est. vs Actual Cost</div>
            <div className="kv-val mono">
              {usage
                ? `$${(usage.estimated_cost_usd ?? 0).toFixed(4)} / $${(usage.actual_cost_usd ?? 0).toFixed(4)}`
                : 'N/A'}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">GitHub Comment Status</div>
            <div className="kv-val">{feedbackState?.status || 'not published'}</div>
          </div>
        </div>
      </div>

      {guardrails && (
        <div className="card">
          <div className="finding-head" style={{ marginBottom: '0.5rem' }}>
            <h3 className="card-title" style={{ margin: 0 }}>
              AI Guardrails &amp; Processing Decisions
            </h3>
            {guardrails.response_status && (
              <span className={`badge badge-${guardrails.response_status}`}>{guardrails.response_status}</span>
            )}
          </div>
          <div className="kv-grid">
            <div className="kv-item">
              <div className="kv-label">Accepted Findings</div>
              <div className="kv-val">{guardrails.accepted_count ?? '-'}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Rejected Findings</div>
              <div className="kv-val">{guardrails.rejected_count ?? 0}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Duplicates Removed</div>
              <div className="kv-val">{guardrails.duplicates_removed ?? 0}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Secrets Redacted</div>
              <div className="kv-val">{guardrails.redactions_total ?? 0}</div>
            </div>
          </div>
          {guardrails.warnings && guardrails.warnings.length > 0 && (
            <div className="alert alert-warn" style={{ marginTop: '0.7rem', marginBottom: 0 }}>
              {guardrails.warnings.map((w, i) => (
                <div key={i}>{w}</div>
              ))}
            </div>
          )}
          {guardrails.rejected_findings && guardrails.rejected_findings.length > 0 && (
            <div style={{ marginTop: '0.7rem' }}>
              <div className="muted" style={{ fontWeight: 600, marginBottom: '0.35rem' }}>
                Rejected Findings Explained:
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>File Path</th>
                      <th>Line</th>
                      <th>Title</th>
                      <th>Rejection Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {guardrails.rejected_findings.map((rf, idx) => (
                      <tr key={idx}>
                        <td className="mono">{rf.file_path || '(empty)'}</td>
                        <td className="mono">{rf.start_line ?? '-'}</td>
                        <td>{rf.title || '-'}</td>
                        <td className="mono">{rf.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          <p className="muted" style={{ margin: '0.6rem 0 0' }}>
            Guardrails reduce common attribution and leakage risks but do not guarantee correctness or eliminate hallucinations.
          </p>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Findings ({audit.findings.length})</h3>
        {audit.findings.length === 0 ? (
          <div className="empty-state">
            No vulnerabilities or logic defects reported in this scan.
          </div>
        ) : (
          audit.findings.map((f) => (
            <div key={f.id} className="finding-card">
              <div className="finding-head">
                <div>
                  <strong>{f.title}</strong>
                  <div className="mono muted">
                    {f.file_path}:{f.start_line ?? 1}
                    {f.end_line && f.end_line !== f.start_line ? `-${f.end_line}` : ''} &middot; {f.tool_name} ({f.detection_layer})
                  </div>
                </div>
                <div className="finding-meta">
                  <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                  <span className="badge badge-config">Cat {f.category_id}</span>
                  <span className="badge badge-cache">{f.primary_cwe}</span>
                  <span className={`badge badge-${f.verification_status}`}>{f.verification_status}</span>
                </div>
              </div>

              <p style={{ margin: '0.5rem 0', fontSize: '0.86rem' }}>{f.description}</p>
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
                  onChange={(e) => setFeedbackNotes((prev) => ({ ...prev, [f.id]: e.target.value }))}
                />
                <button
                  className="btn btn-confirm btn-sm"
                  disabled={savingId === f.id}
                  onClick={() => void handleFeedback(f.id, 'confirmed')}
                >
                  {savingId === f.id ? 'Saving...' : 'Confirm'}
                </button>
                <button
                  className="btn btn-fp btn-sm"
                  disabled={savingId === f.id}
                  onClick={() => void handleFeedback(f.id, 'false_positive')}
                >
                  False Positive
                </button>
                <button
                  className="btn btn-sm"
                  disabled={savingId === f.id}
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
  );
}
