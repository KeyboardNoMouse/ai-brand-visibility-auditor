export type Status = { enabled: boolean; gemini: boolean; exa: boolean };
export type Job = {
  id: string;
  name: string;
  url: string;
  status: string;
  created: string;
  score: number | null;
  error?: string;
  result?: Report;
};
type Run = {
  prompt: string;
  repeat: number;
  brands?: string[];
  error?: string;
  recognition?: string;
  description?: string;
};
export type Report = {
  id: string;
  name: string;
  url: string;
  category: string;
  source: string;
  captured: string;
  score: number | null;
  words: number | null;
  reason?: string;
  llms_links: number | null;
  images?: number;
  missing?: number;
  robots: string;
  llms: string;
  types?: string[];
  heads?: Record<string, number>;
  bots: { bot: string; group: string; allowed: boolean | null }[];
  checks: {
    label: string;
    detail: string;
    points: number;
    earned: number;
    fix: string | null;
  }[];
  ai: null | {
    error?: string;
    model: string;
    valid: number;
    total: number;
    metrics: {
      name: string;
      rate: number | null;
      hits: number;
      share: number | null;
    }[];
    runs: Run[];
    probes: Run[];
  };
  retrieval: null | {
    error?: string;
    valid: number;
    domain_hits: number;
    page_hits: number;
    queries: {
      query: string;
      domain_rank: number | null;
      page_rank: number | null;
      above: string[];
      error?: string;
    }[];
  };
};
