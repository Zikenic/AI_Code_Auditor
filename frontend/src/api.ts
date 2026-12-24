import {
  AuditConfigKey,
  AuditListResponse,
  AuditResponse,
  BatchListResponse,
  BatchPRInput,
  BatchPreviewResponse,
  BatchRecord,
  DiscoveredPRPage,
  OverviewStats,
  RepositoryConfig,
  RuntimeSettings,
} from './types';

export type {
  AuditListItem,
  AuditListResponse,
  AuditResponse,
  FindingDetail,
  RepositoryConfig,
} from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const payload = await res.json();
      if (payload?.error?.message) {
        message = payload.error.message;
      } else if (payload?.detail) {
        message = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      const text = await res.text().catch(() => '');
      if (text) message = `${message}: ${text}`;
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchOverview(): Promise<OverviewStats> {
  return requestJson<OverviewStats>('/api/v1/overview');
}

export async function fetchAudits(params: {
  repository?: string;
  status?: string;
  configuration?: string;
  batch_id?: string;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
  limit?: number;
  offset?: number;
  signal?: AbortSignal;
}): Promise<AuditListResponse> {
  const qs = new URLSearchParams();
  if (params.repository) qs.set('repository', params.repository);
  if (params.status) qs.set('status', params.status);
  if (params.configuration) qs.set('configuration', params.configuration);
  if (params.batch_id) qs.set('batch_id', params.batch_id);
  if (params.sort_by) qs.set('sort_by', params.sort_by);
  if (params.sort_order) qs.set('sort_order', params.sort_order);
  qs.set('limit', String(params.limit ?? 20));
  qs.set('offset', String(params.offset ?? 0));
  return requestJson<AuditListResponse>(`/api/v1/audits?${qs.toString()}`, {
    signal: params.signal,
  });
}

export async function fetchAuditDetail(auditId: string): Promise<AuditResponse> {
  return requestJson<AuditResponse>(`/api/v1/audits/${encodeURIComponent(auditId)}`);
}

export async function publishAuditFeedback(auditId: string): Promise<{
  audit_id: string;
  status: string;
  comment_id: number | null;
  message: string;
  error: string | null;
}> {
  return requestJson(`/api/v1/audits/${encodeURIComponent(auditId)}/publish-feedback`, {
    method: 'POST',
  });
}

export async function submitFindingFeedback(
  findingId: string,
  payload: {
    verification_status: 'unverified' | 'confirmed' | 'false_positive';
    feedback_note?: string | null;
    feedback_by?: string | null;
  }
): Promise<void> {
  await requestJson(`/api/v1/findings/${encodeURIComponent(findingId)}/feedback`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function fetchRepositories(): Promise<RepositoryConfig[]> {
  return requestJson<RepositoryConfig[]>('/api/v1/repositories');
}

export async function updateRepositoryConfig(
  fullName: string,
  payload: {
    default_configuration: AuditConfigKey;
    config: Record<string, unknown>;
  }
): Promise<RepositoryConfig> {
  const trimmed = fullName.trim();
  if (!/^[^/\s]+\/[^/\s]+$/.test(trimmed)) {
    throw new Error('Repository must be in owner/repo format.');
  }
  const [owner, repo] = trimmed.split('/');
  return requestJson<RepositoryConfig>(
    `/api/v1/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/config`,
    {
      method: 'PUT',
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchRepositoryPulls(params: {
  repository: string;
  state?: 'open' | 'closed' | 'all';
  page?: number;
  per_page?: number;
}): Promise<DiscoveredPRPage> {
  const trimmed = params.repository.trim();
  if (!/^[^/\s]+\/[^/\s]+$/.test(trimmed)) {
    throw new Error('Repository must be in owner/repo format.');
  }
  const [owner, repo] = trimmed.split('/');
  const qs = new URLSearchParams();
  qs.set('state', params.state ?? 'open');
  qs.set('page', String(params.page ?? 1));
  qs.set('per_page', String(params.per_page ?? 30));
  return requestJson<DiscoveredPRPage>(
    `/api/v1/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/pulls?${qs.toString()}`
  );
}

export async function previewBatchReview(payload: {
  repository: string;
  configuration: AuditConfigKey;
  pull_requests: BatchPRInput[];
  force_rescan: boolean;
  budget_limit_usd?: number | null;
  per_audit_budget_usd?: number | null;
}): Promise<BatchPreviewResponse> {
  return requestJson<BatchPreviewResponse>('/api/v1/batches/preview', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function createBatchReview(payload: {
  repository: string;
  configuration: AuditConfigKey;
  pull_requests: BatchPRInput[];
  max_concurrency?: number;
  budget_limit_usd?: number | null;
  per_audit_budget_usd?: number | null;
  publish_github_comments?: boolean;
  force_rescan?: boolean;
}): Promise<BatchRecord> {
  return requestJson<BatchRecord>('/api/v1/batches', {
    method: 'POST',
    body: JSON.stringify({
      ...payload,
      publish_github_comments: Boolean(payload.publish_github_comments),
    }),
  });
}

export async function fetchBatches(limit = 25, offset = 0): Promise<BatchListResponse> {
  return requestJson<BatchListResponse>(`/api/v1/batches?limit=${limit}&offset=${offset}`);
}

export async function fetchBatchDetail(batchId: string): Promise<BatchRecord> {
  return requestJson<BatchRecord>(`/api/v1/batches/${encodeURIComponent(batchId)}`);
}

export async function retryFailedBatch(batchId: string): Promise<BatchRecord> {
  return requestJson<BatchRecord>(`/api/v1/batches/${encodeURIComponent(batchId)}/retry-failed`, {
    method: 'POST',
  });
}

export async function retrySingleBatchAudit(batchId: string, auditId: string): Promise<BatchRecord> {
  return requestJson<BatchRecord>(
    `/api/v1/batches/${encodeURIComponent(batchId)}/audits/${encodeURIComponent(auditId)}/retry`,
    { method: 'POST' }
  );
}

export async function resumePausedBatch(batchId: string): Promise<BatchRecord> {
  return requestJson<BatchRecord>(
    `/api/v1/batches/${encodeURIComponent(batchId)}/resume`,
    { method: 'POST' }
  );
}

export async function fetchRuntimeSettings(): Promise<RuntimeSettings> {
  return requestJson<RuntimeSettings>('/api/v1/settings/runtime');
}
