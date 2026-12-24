export type AuditConfigKey = 'A' | 'B' | 'C' | 'D';

export type NavTab = 'overview' | 'pulls' | 'batches' | 'history' | 'detail' | 'settings';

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
  batch_id: string | null;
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
  default_configuration: AuditConfigKey;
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

export interface PreviousReviewInfo {
  audit_id: string;
  status: string;
  configuration: string;
  head_commit: string;
  finding_count: number;
  same_commit: boolean;
  created_at: string;
}

export interface DiscoveredPR {
  number: number;
  title: string;
  author: string;
  state: string;
  draft: boolean;
  base_ref: string;
  base_sha: string;
  head_ref: string;
  head_sha: string;
  html_url: string;
  created_at: string;
  updated_at: string;
  labels: string[];
  body_preview: string;
  previous_review: PreviousReviewInfo | null;
}

export interface DiscoveredPRPage {
  repository: string;
  items: DiscoveredPR[];
  page: number;
  per_page: number;
  has_next: boolean;
  rate_limit_remaining: number | null;
  rate_limit_reset: string | null;
}

export interface BatchPRInput {
  pr_number: number;
  title: string;
  author: string;
  base_sha: string | null;
  head_sha: string;
  html_url?: string;
  base_ref?: string;
  head_ref?: string;
}

export interface BatchPreviewResponse {
  repository: string;
  configuration: AuditConfigKey;
  max_batch_size: number;
  to_run_count: number;
  skipped_count: number;
  will_run: Array<{
    pr_number: number;
    title: string;
    head_sha: string;
    estimated_tokens: number;
    estimated_cost_usd: number;
  }>;
  will_skip: Array<{
    pr_number: number;
    head_sha: string;
    reason: string;
    existing_audit_id?: string;
  }>;
  estimated_prompt_tokens_total: number;
  estimated_completion_tokens_total: number;
  estimated_total_tokens: number;
  estimated_cost_usd: number;
  is_estimate: boolean;
  budget_limit_usd: number | null;
  exceeds_batch_budget_estimate: boolean;
  note: string;
}

export interface BatchAuditItem {
  audit_id: string;
  pr_number: number | null;
  title: string | null;
  author: string | null;
  head_commit: string;
  base_commit: string | null;
  configuration: string;
  status: string;
  finding_count: number;
  duration_seconds: number | null;
  error_message: string | null;
  estimated_cost_usd: number;
  actual_cost_usd: number;
  unknown_cost_usd: number;
  total_tokens: number;
  retry_count: number;
  guardrail_warnings: string[];
}

export interface BatchRecord {
  batch_id: string;
  repository: string;
  configuration: AuditConfigKey;
  status: string;
  max_concurrency: number;
  budget_limit_usd: number | null;
  per_audit_budget_usd: number | null;
  estimated_cost_usd: number;
  reserved_cost_usd: number;
  actual_cost_usd: number;
  unknown_cost_usd: number;
  unknown_cost_count: number;
  remaining_budget_usd: number | null;
  total_tokens: number;
  publish_github_comments: boolean;
  force_rescan: boolean;
  total_count: number;
  pending_count: number;
  running_count: number;
  completed_count: number;
  partial_count: number;
  failed_count: number;
  skipped_count: number;
  skipped_items: Array<{ pr_number: number; reason: string; existing_audit_id?: string }>;
  audits: BatchAuditItem[];
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface BatchListResponse {
  items: BatchRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface OverviewStats {
  total_audits: number;
  completed_audits: number;
  running_audits: number;
  pending_audits: number;
  partial_audits: number;
  failed_audits: number;
  superseded_audits: number;
  total_batches: number;
  total_findings: number;
  findings_by_severity: {
    critical: number;
    high: number;
    medium: number;
    low: number;
  };
  findings_by_layer: Record<string, number>;
  feedback_stats: {
    confirmed: number;
    false_positive: number;
    unverified: number;
  };
  usage: {
    audits_with_usage: number;
    total_tokens: number;
    total_estimated_cost_usd: number;
    total_actual_cost_usd: number;
  };
  recent_activity: Array<{
    audit_id: string;
    batch_id: string | null;
    repository: string;
    pr_number: number | null;
    configuration: string;
    status: string;
    finding_count: number;
    duration_seconds: number | null;
    created_at: string;
  }>;
}

export interface RuntimeSettings {
  max_batch_size: number;
  default_max_concurrency: number;
  default_per_audit_budget_usd: number;
  default_batch_budget_usd: number;
  max_input_chars: number;
  max_input_tokens: number;
  max_file_bytes: number;
  github_token_configured: boolean;
  github_feedback_enabled: boolean;
  llm_credentials_configured: boolean;
  llm_model: string | null;
  api_auth_enabled: boolean;
}
