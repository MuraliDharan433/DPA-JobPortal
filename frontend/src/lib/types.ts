export type Status = "found" | "tailored" | "ready" | "applied" | "viewed" | "interview" | "offer" | "rejected" | "failed";

export interface Job {
  id: number; source: string; ats: string; title: string; company: string; location: string;
  url: string; score: number; posted_at: string; created_at: string; has_description: boolean;
  status?: Status | null; application_id?: number | null;
}
export interface TimelineEvent { ts: string; message: string }
export interface Application {
  id: number; status: Status; job: Job; applied_at: string | null; updated_at: string;
  last_error: string; auto_supported: boolean; has_resume: boolean; applying?: boolean; pending_questions?: string[];
  // detail view only
  resume_text?: string; cover_letter?: string; notes?: string; description?: string;
  matched?: string[]; missing?: string[]; events?: TimelineEvent[];
}
export interface Stats {
  daily: DayCount[];
  by_status: Record<string, number>; by_source: Record<string, number>;
  total_jobs: number; next_runs: Record<string, string | null>;
}
export interface LogEntry { ts: string; kind: string; message: string }
export interface Profile {
  name: string; email: string; phone: string; location: string; links: Record<string, string>;
  base_resume: string; target_roles: string[]; locations: string[]; exclude_keywords: string[];
  companies: { ats: string; slug: string }[]; sources: string[]; min_score: number;
  apply_mode: "review" | "auto"; dry_run: boolean; schedule_minutes: number; max_per_run: number;
  scheduler_on: boolean; imap_host: string; imap_user: string; imap_password: string;
  adzuna_id: string; adzuna_key: string; adzuna_country: string; include_unknown_location: boolean; portal_search: boolean; answers: { match: string; value: string }[]; llm: string;
}
export interface DayCount { date: string; count: number }
export interface NeedItem { id: string; kind: string; title: string; message: string; action: { type: string; url?: string; label: string; portal?: string; disabled?: boolean } }
