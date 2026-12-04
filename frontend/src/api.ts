export interface FindingDetail {
  id: string;
  tool_name: string;
  detection_layer: string;
  category_id: number;
  primary_cwe: string;
  file_path: string;
  start_line: number | null;
  end_line: number | null;
  severity: string;
  title: string;
  description: string;
  suggestion: string | null;
  verification_status: 'unverified' | 'confirmed' | 'false_positive' | string;
  feedback_note: string | null;
  feedback_by: string | null;
  feedback_at: string | null;
}

export interface AuditListItem {
  audit_id: string;
  request_id: string;
  status: string;
  repository: string;
  head_commit: string;
  base_commit: string | null;
  pr_number: number | null;
  configuration: string;
  created_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  error_message: string | null;
  finding_count: number;
  superseded_by_audit_id: string | null;
  cache_hit_from_audit_id: string | null;
}

export interface AuditResponse extends AuditListItem {
  findings: FindingDetail[];
  provenance: Record<string, unknown>;
}

export interface AuditListResponse {
  items: AuditListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface RepositoryConfig {
  id: string;
  full_name: string;
  html_url: string | null;
  default_configuration: 'A' | 'B' | 'C' | 'D';
  config: {
    include_globs?: string[];
    exclude_globs?: string[];
    min_severity?: string;
    max_api_cost_usd?: number;
    [key: string]: unknown;
  };
  created_at: string;
  updated_at: string;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchAudits(params: {
  repository?: string;
  status?: string;
  limit?: number;
  offset?: number;
  signal?: AbortSignal;
}): Promise<AuditListResponse> {
  const qs = new URLSearchParams();
  if (params.repository) qs.set('repository', params.repository);
  if (params.status) qs.set('status', params.status);
  qs.set('limit', String(params.limit ?? 50));
  qs.set('offset', String(params.offset ?? 0));
  return requestJson<AuditListResponse>(`/api/v1/audits?${qs.toString()}`, {
    signal: params.signal,
  });
}

export async function fetchAuditDetail(auditId: string): Promise<AuditResponse> {
  return requestJson<AuditResponse>(`/api/v1/audits/${encodeURIComponent(auditId)}`);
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
    default_configuration: 'A' | 'B' | 'C' | 'D';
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
