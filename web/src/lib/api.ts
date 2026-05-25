const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${res.statusText}`);
  }
  return res.json();
}

export interface ArticleListItem {
  id: string;
  title: string;
  title_zh: string;
  url: string;
  source_name: string;
  source_type: string;
  status: string;
  language: string;
  published_at: string | null;
  fetched_at: string | null;
}

export interface ArticleDetail extends ArticleListItem {
  authors: string[];
  content_hash: string;
  raw_text: string;
  cleaned_text: string;
  summary_zh: string;
  content_zh: string;
  raw_metadata: Record<string, unknown>;
  classification: {
    category: string;
    sub_category: string | null;
    confidence: number;
    keywords: string[];
    reasoning: string;
  } | null;
  score: {
    overall: number;
    technical_novelty: number;
    engineering_usability: number;
    lab_fitness: number;
    community_activity: number;
    risk_level: string;
    reasoning: string;
  } | null;
}

export interface ReportListItem {
  id: string;
  title: string;
  type: string;
  week_start: string;
  week_end: string;
  article_count: number;
  status: string;
  created_at: string;
}

export interface ReportDetail extends ReportListItem {
  content_md: string;
  top_recommendations: Array<{
    title: string;
    title_zh: string;
    url: string;
    score: number;
    reason: string;
    category: string;
    source: string;
  }>;
}

export interface DashboardStats {
  week_start: string;
  week_end: string;
  total_collected: number;
  total_scored: number;
  top_recommendations: Array<{
    article_id: string;
    title: string;
    title_zh: string;
    url: string;
    overall_score: number;
    risk_level: string;
    reasoning: string;
  }>;
  category_breakdown: Record<string, number>;
}

export async function getDashboardStats(): Promise<DashboardStats> {
  return fetchJSON("/dashboard/stats");
}

export async function getArticles(params?: {
  page?: number;
  page_size?: number;
  status?: string;
  category?: string;
  search?: string;
}): Promise<{ total: number; page: number; page_size: number; items: ArticleListItem[] }> {
  const sp = new URLSearchParams();
  if (params?.page) sp.set("page", String(params.page));
  if (params?.page_size) sp.set("page_size", String(params.page_size));
  if (params?.status) sp.set("status", params.status);
  if (params?.category) sp.set("category", params.category);
  if (params?.search) sp.set("search", params.search);
  const qs = sp.toString();
  return fetchJSON(`/articles${qs ? `?${qs}` : ""}`);
}

export async function getArticle(id: string): Promise<ArticleDetail> {
  return fetchJSON(`/articles/${id}`);
}

export async function getReports(): Promise<{ total: number; items: ReportListItem[] }> {
  return fetchJSON("/reports?limit=20");
}

export async function getReport(id: string): Promise<ReportDetail> {
  return fetchJSON(`/reports/${id}`);
}
