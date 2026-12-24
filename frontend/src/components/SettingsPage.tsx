import { useCallback, useEffect, useState } from 'react';
import { fetchRepositories, fetchRuntimeSettings, updateRepositoryConfig } from '../api';
import { AuditConfigKey, RepositoryConfig, RuntimeSettings } from '../types';

interface SettingsPageProps {
  showToast: (msg: string) => void;
}

export function SettingsPage({ showToast }: SettingsPageProps) {
  const [repositories, setRepositories] = useState<RepositoryConfig[]>([]);
  const [runtime, setRuntime] = useState<RuntimeSettings | null>(null);
  const [newRepoName, setNewRepoName] = useState('');
  const [newRepoConfig, setNewRepoConfig] = useState<AuditConfigKey>('A');
  const [loading, setLoading] = useState(false);
  const [savingRepoId, setSavingRepoId] = useState<string | null>(null);
  const [addingRepo, setAddingRepo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [reposData, rtData] = await Promise.all([fetchRepositories(), fetchRuntimeSettings()]);
      setRepositories(reposData);
      setRuntime(rtData);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load settings.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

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
      await loadAll();
      showToast('Repository configuration saved');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to register repository.');
    } finally {
      setAddingRepo(false);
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
      await loadAll();
      showToast('Config saved');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to save repository config.');
    } finally {
      setSavingRepoId(null);
    }
  }

  return (
    <section>
      {error && <div className="alert alert-error">{error}</div>}

      {runtime && (
        <div className="card">
          <h3 className="card-title">Runtime Guardrails &amp; Integration Status</h3>
          <div className="kv-grid">
            <div className="kv-item">
              <div className="kv-label">Max Batch Size</div>
              <div className="kv-val">{runtime.max_batch_size} PRs</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Default Concurrency</div>
              <div className="kv-val">{runtime.default_max_concurrency}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Per-Audit / Batch Budget</div>
              <div className="kv-val mono">
                ${runtime.default_per_audit_budget_usd.toFixed(2)} / ${runtime.default_batch_budget_usd.toFixed(2)}
              </div>
            </div>
            <div className="kv-item">
              <div className="kv-label">Max Input Limit</div>
              <div className="kv-val mono">{runtime.max_input_tokens.toLocaleString()} tok</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">GitHub Token</div>
              <div className="kv-val">{runtime.github_token_configured ? 'Configured' : 'Not set'}</div>
            </div>
            <div className="kv-item">
              <div className="kv-label">LLM Gateway</div>
              <div className="kv-val">
                {runtime.llm_credentials_configured ? `Configured (${runtime.llm_model})` : 'Not set'}
              </div>
            </div>
          </div>
          <p className="muted" style={{ margin: '0.6rem 0 0' }}>
            Credentials are never exposed in the UI or API responses. Configure them via environment variables.
          </p>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Register or Configure Repository</h3>
        <form className="toolbar" style={{ marginBottom: 0 }} onSubmit={(e) => void handleAddRepo(e)}>
          <input
            type="text"
            placeholder="owner/repo"
            value={newRepoName}
            onChange={(e) => setNewRepoName(e.target.value)}
            style={{ minWidth: '220px', flex: '1' }}
          />
          <select value={newRepoConfig} onChange={(e) => setNewRepoConfig(e.target.value as AuditConfigKey)}>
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

      {loading && repositories.length === 0 && (
        <div className="card muted">Loading repository configurations...</div>
      )}

      {!loading && repositories.length === 0 && (
        <div className="card empty-state">
          No repositories registered yet. Add an <span className="mono">owner/repo</span> above or fetch pull requests.
        </div>
      )}

      {repositories.map((repo, idx) => (
        <div key={repo.id} className="card">
          <div className="finding-head" style={{ marginBottom: '0.7rem' }}>
            <strong>{repo.full_name}</strong>
            <button
              className="btn btn-primary btn-sm"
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
                  const val = e.target.value as AuditConfigKey;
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
                    prev.map((r, i) => (i === idx ? { ...r, config: { ...r.config, min_severity: val } } : r))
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
                    prev.map((r, i) => (i === idx ? { ...r, config: { ...r.config, max_api_cost_usd: val } } : r))
                  );
                }}
              />
            </div>
            <div className="form-field">
              <label>Include Globs</label>
              <input
                type="text"
                value={(repo.config.include_globs || ['**/*.py']).join(', ')}
                onChange={(e) => {
                  const globs = e.target.value
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean);
                  setRepositories((prev) =>
                    prev.map((r, i) => (i === idx ? { ...r, config: { ...r.config, include_globs: globs } } : r))
                  );
                }}
              />
            </div>
            <div className="form-field">
              <label>Exclude Globs</label>
              <input
                type="text"
                value={(repo.config.exclude_globs || ['tests/**']).join(', ')}
                onChange={(e) => {
                  const globs = e.target.value
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean);
                  setRepositories((prev) =>
                    prev.map((r, i) => (i === idx ? { ...r, config: { ...r.config, exclude_globs: globs } } : r))
                  );
                }}
              />
            </div>
          </div>
        </div>
      ))}
    </section>
  );
}
