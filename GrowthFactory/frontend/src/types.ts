// Shared API types — mirror the backend `to_dict()` shapes.

export interface User {
  id: number;
  email: string;
  is_verified: boolean;
}

export interface Criterion {
  key: string;
  label: string;
  description: string;
  weight: number;
  active: boolean;
}

export interface Score {
  criterion: string;
  value: number;
  rationale: string | null;
}

export interface GithubRepo {
  full_name: string;
  html_url: string;
  description: string | null;
  stars: number;
  language: string | null;
}

export interface Contact {
  emails: string[];
  links: Record<string, string>;
}

export type StartupStatus = "pending" | "scored" | "failed";

export interface Startup {
  id: number;
  name: string;
  url: string | null;
  description: string | null;
  source: string;
  source_id: string | null;
  hn_points: number | null;
  status: StartupStatus;
  overall_score: number | null;
  created_at: string | null;
  scored_at: string | null;
  github_repos: GithubRepo[];
  contact: Contact;
  scores?: Record<string, Score>;
  // present only on the saved-list response
  notes?: string | null;
  saved_id?: number;
}

export interface ListParams {
  q?: string;
  sort?: string; // "overall" or a criterion key
  order?: "asc" | "desc";
  status?: StartupStatus;
  min_score?: number;
  limit?: number;
  offset?: number;
}
