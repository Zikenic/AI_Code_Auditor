import { useEffect, useMemo, useState } from 'react';
import {
  createBatchReview,
  fetchRepositories,
  fetchRepositoryPulls,
  previewBatchReview,
} from '../api';
import {
  AuditConfigKey,
  BatchPreviewResponse,
  DiscoveredPR,
  RepositoryConfig,
} from '../types';

interface PullRequestsPageProps {
  onBatchCreated: (batchId: string) => void;
  showToast: (msg: string) => void;
}

export function PullRequestsPage({ onBatchCreated, showToast }: PullRequestsPageProps) {
  const [repos, setRepos] = useState<RepositoryConfig[]>([]);
  const [repoInput, setRepoInput] = useState('');
  const [prState, setPrState] = useState<'open' | 'closed' | 'all'>('open');
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [prs, setPrs] = useState<DiscoveredPR[]>([]);
  const [rateLimit, setRateLimit] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [selectedNumbers, setSelectedNumbers] = useState<Set<number>>(new Set());
  const [configuration, setConfiguration] = useState<AuditConfigKey>('A');
  const [forceRescan, setForceRescan] = useState(false);
  const [publishComments, setPublishComments] = useState(false);
  const [maxConcurrency, setMaxConcurrency] = useState(2);
  const [batchBudget, setBatchBudget] = useState('5.0');
  const [perAuditBudget, setPerAuditBudget] = useState('1.5');
  const [preview, setPreview] = useState<BatchPreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchRepositories()
      .then((list) => {
        setRepos(list);
        if (list.length > 0 && !repoInput) {
          setRepoInput(list[0].full_name);
          setConfiguration(list[0].default_configuration || 'A');
        }
      })
      .catch(() => {
        // Non-fatal: user can type owner/repo manually
      });
  }, []);

  async function loadPulls(targetPage = 1) {
    const trimmed = repoInput.trim();
    if (!trimmed) {
      setError('Enter or select a GitHub repository in owner/repo format.');
      return;
    }
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      const res = await fetchRepositoryPulls({
        repository: trimmed,
        state: prState,
        page: targetPage,
        per_page: 25,
      });
      setPrs(res.items);
      setPage(res.page);
      setHasNext(res.has_next);
      setRateLimit(res.rate_limit_remaining);
      setSelectedNumbers(new Set());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to fetch pull requests.');
      setPrs([]);
    } finally {
      setLoading(false);
    }
  }

  const filteredPrs = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return prs;
    return prs.filter(
      (pr) =>
        String(pr.number).includes(q) ||
        pr.title.toLowerCase().includes(q) ||
        pr.author.toLowerCase().includes(q)
    );
  }, [prs, search]);

  const allVisibleSelected =
    filteredPrs.length > 0 && filteredPrs.every((pr) => selectedNumbers.has(pr.number));

  function toggleSelectAll() {
    if (allVisibleSelected) {
      setSelectedNumbers(new Set());
    } else {
      setSelectedNumbers(new Set(filteredPrs.map((p) => p.number)));
    }
  }

  function toggleOne(prNumber: number) {
    setSelectedNumbers((prev) => {
      const next = new Set(prev);
      if (next.has(prNumber)) next.delete(prNumber);
      else next.add(prNumber);
      return next;
    });
    setPreview(null);
  }

  function selectedPayload() {
    return prs
      .filter((p) => selectedNumbers.has(p.number))
      .map((p) => ({
        pr_number: p.number,
        title: p.title,
        author: p.author,
        base_sha: p.base_sha || null,
        head_sha: p.head_sha,
        html_url: p.html_url,
        base_ref: p.base_ref,
        head_ref: p.head_ref,
      }));
  }

  async function handlePreview() {
    const items = selectedPayload();
    if (items.length === 0) return;
    setPreviewing(true);
    setError(null);
    try {
      const res = await previewBatchReview({
        repository: repoInput.trim(),
        configuration,
        pull_requests: items,
        force_rescan: forceRescan,
        budget_limit_usd: Number(batchBudget) || null,
        per_audit_budget_usd: Number(perAuditBudget) || null,
      });
      setPreview(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to preview batch.');
    } finally {
      setPreviewing(false);
    }
  }

  async function handleStartBatch() {
    const items = selectedPayload();
    if (items.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const batch = await createBatchReview({
        repository: repoInput.trim(),
        configuration,
        pull_requests: items,
        max_concurrency: maxConcurrency,
        budget_limit_usd: Number(batchBudget) || null,
        per_audit_budget_usd: Number(perAuditBudget) || null,
        publish_github_comments: publishComments,
        force_rescan: forceRescan,
      });
      showToast(`Batch ${batch.batch_id} created (${batch.total_count} PRs)`);
      setPreview(null);
      setSelectedNumbers(new Set());
      onBatchCreated(batch.batch_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to start batch review.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="finding-head" style={{ marginBottom: '0.7rem' }}>
          <div>
            <h3 className="card-title" style={{ margin: 0 }}>
              Manual GitHub PR Discovery (Webhook-Independent)
            </h3>
            <div className="muted">
              Fetch open pull requests directly via the GitHub REST API — no webhook or public tunnel required.
            </div>
          </div>
          {rateLimit !== null && (
            <span className="badge badge-info">GitHub Rate Limit Remaining: {rateLimit}</span>
          )}
        </div>

        <form
          className="toolbar"
          style={{ marginBottom: 0 }}
          onSubmit={(e) => {
            e.preventDefault();
            void loadPulls(1);
          }}
        >
          <input
            type="text"
            list="registered-repos"
            placeholder="owner/repo"
            style={{ minWidth: '220px', flex: '1' }}
            value={repoInput}
            onChange={(e) => setRepoInput(e.target.value)}
          />
          <datalist id="registered-repos">
            {repos.map((r) => (
              <option key={r.id} value={r.full_name} />
            ))}
          </datalist>
          <select value={prState} onChange={(e) => setPrState(e.target.value as 'open' | 'closed' | 'all')}>
            <option value="open">Open PRs</option>
            <option value="closed">Closed PRs</option>
            <option value="all">All PRs</option>
          </select>
          <button className="btn btn-primary" type="submit" disabled={loading}>
            {loading ? 'Fetching...' : 'Fetch PRs'}
          </button>
        </form>
      </div>

      {prs.length > 0 && (
        <div className="card">
          <div className="toolbar">
            <input
              type="text"
              placeholder="Search #number, title, or author..."
              style={{ minWidth: '240px', flex: '1' }}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <span className="muted">{selectedNumbers.size} selected</span>
            <select
              value={configuration}
              onChange={(e) => {
                setConfiguration(e.target.value as AuditConfigKey);
                setPreview(null);
              }}
            >
              <option value="A">Config A (Static Only)</option>
              <option value="B">Config B (LLM Only)</option>
              <option value="C">Config C (Hybrid Triage)</option>
              <option value="D">Config D (Hybrid + Repo Context)</option>
            </select>
            <button
              className="btn"
              disabled={selectedNumbers.size === 0 || previewing}
              onClick={() => void handlePreview()}
            >
              {previewing ? 'Estimating...' : 'Preview Workload'}
            </button>
            <button
              className="btn btn-primary"
              disabled={selectedNumbers.size === 0 || submitting}
              onClick={() => void handleStartBatch()}
            >
              {submitting ? 'Starting...' : `Start Batch (${selectedNumbers.size})`}
            </button>
          </div>

          <div className="form-grid" style={{ marginBottom: '0.85rem' }}>
            <div className="form-field">
              <label>Concurrency (1–5)</label>
              <input
                type="number"
                min={1}
                max={5}
                value={maxConcurrency}
                onChange={(e) => setMaxConcurrency(Math.max(1, Math.min(5, Number(e.target.value) || 1)))}
              />
            </div>
            <div className="form-field">
              <label>Batch Budget Limit (USD)</label>
              <input
                type="number"
                min={0}
                step="0.5"
                value={batchBudget}
                onChange={(e) => setBatchBudget(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label>Per-Audit Budget Limit (USD)</label>
              <input
                type="number"
                min={0}
                step="0.25"
                value={perAuditBudget}
                onChange={(e) => setPerAuditBudget(e.target.value)}
              />
            </div>
            <div className="form-field" style={{ justifyContent: 'center', gap: '0.4rem' }}>
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={forceRescan}
                  onChange={(e) => {
                    setForceRescan(e.target.checked);
                    setPreview(null);
                  }}
                />
                Force re-review (ignore duplicates)
              </label>
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={publishComments}
                  onChange={(e) => setPublishComments(e.target.checked)}
                />
                Auto-publish GitHub comments (off by default)
              </label>
            </div>
          </div>

          {preview && (
            <div className="preview-panel">
              <div className="finding-head">
                <strong>Batch Workload &amp; Estimate Preview</strong>
                <span className="badge badge-info">Estimate (not billed cost)</span>
              </div>
              <div className="kv-grid" style={{ marginTop: '0.6rem' }}>
                <div className="kv-item">
                  <div className="kv-label">Will Run</div>
                  <div className="kv-val">{preview.to_run_count} PR(s)</div>
                </div>
                <div className="kv-item">
                  <div className="kv-label">Will Skip (Duplicates)</div>
                  <div className="kv-val">{preview.skipped_count} PR(s)</div>
                </div>
                <div className="kv-item">
                  <div className="kv-label">Est. Tokens</div>
                  <div className="kv-val">{preview.estimated_total_tokens.toLocaleString()}</div>
                </div>
                <div className="kv-item">
                  <div className="kv-label">Est. AI Cost</div>
                  <div className="kv-val">${preview.estimated_cost_usd.toFixed(4)}</div>
                </div>
              </div>
              {preview.exceeds_batch_budget_estimate && (
                <div className="alert alert-warn" style={{ marginTop: '0.6rem', marginBottom: 0 }}>
                  Estimated cost exceeds the configured batch budget limit (${preview.budget_limit_usd?.toFixed(2)}).
                </div>
              )}
              <p className="muted" style={{ margin: '0.55rem 0 0' }}>
                {preview.note}
              </p>
            </div>
          )}

          <div className="table-wrap" style={{ marginTop: '0.85rem' }}>
            <table>
              <thead>
                <tr>
                  <th style={{ width: '36px' }}>
                    <input type="checkbox" checked={allVisibleSelected} onChange={toggleSelectAll} />
                  </th>
                  <th>PR</th>
                  <th>Title</th>
                  <th>Author</th>
                  <th>Branch / Head SHA</th>
                  <th>Previous Review</th>
                </tr>
              </thead>
              <tbody>
                {filteredPrs.map((pr) => (
                  <tr key={pr.number}>
                    <td>
                      <input
                        type="checkbox"
                        checked={selectedNumbers.has(pr.number)}
                        onChange={() => toggleOne(pr.number)}
                      />
                    </td>
                    <td className="mono">
                      <a href={pr.html_url} target="_blank" rel="noreferrer">
                        #{pr.number}
                      </a>
                    </td>
                    <td>
                      <div>
                        <strong>{pr.title}</strong>{' '}
                        {pr.draft && <span className="badge badge-cache">draft</span>}
                      </div>
                      {pr.labels.length > 0 && (
                        <div className="muted" style={{ marginTop: '0.15rem' }}>
                          {pr.labels.slice(0, 4).join(', ')}
                        </div>
                      )}
                    </td>
                    <td>{pr.author}</td>
                    <td>
                      <div className="mono">
                        {pr.head_ref} &rarr; {pr.base_ref}
                      </div>
                      <div className="mono muted">{pr.head_sha.slice(0, 10)}</div>
                    </td>
                    <td>
                      {pr.previous_review ? (
                        <div>
                          <span className={`badge badge-${pr.previous_review.status}`}>
                            {pr.previous_review.status}
                          </span>{' '}
                          <span className="muted">
                            Config {pr.previous_review.configuration} ({pr.previous_review.finding_count} findings)
                          </span>
                          <div className="muted">
                            {pr.previous_review.same_commit ? 'Same commit' : 'Older commit'}
                          </div>
                        </div>
                      ) : (
                        <span className="muted">Not reviewed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pagination">
            <span>Page {page}</span>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button className="btn btn-sm" disabled={page <= 1 || loading} onClick={() => void loadPulls(page - 1)}>
                Previous
              </button>
              <button className="btn btn-sm" disabled={!hasNext || loading} onClick={() => void loadPulls(page + 1)}>
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {!loading && prs.length === 0 && !error && (
        <div className="card empty-state">
          Enter a GitHub repository (<span className="mono">owner/repo</span>) and click <strong>Fetch PRs</strong> to
          discover pull requests for bulk review.
        </div>
      )}
    </div>
  );
}
