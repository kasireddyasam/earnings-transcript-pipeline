// All calls to the FastAPI backend live here — one place, typed.

const BASE = "http://localhost:8000";

// ---- Types: the shape of data coming back from the API ----
// These mirror what src/api/main.py returns.

export interface Analyst {
  name: string;
  firm: string;
  type: string; // "broker" | "PMS" | "individual"
}

export interface Manager {
  name: string;
  role: string;
}

export interface Quarter {
  quarter: string;
  fiscal_year: string;
  call_date: string;
  duration_min: number;
  duration_is_estimated: boolean;
  keyword_counts: Record<string, number>;
  management: Manager[];
  analysts: Analyst[];
  summary_bullets: string[];
  raw_materials: string[];
  legal_issues: string[];
  pdf_s3_key: string;
}

export interface GridData {
  company: {
    bse_scrip_code: string;
    canonical_name: string;
    slug: string;
  };
  quarters: Quarter[];
}

export interface CompanySearchResult {
  scrip: string;
  name: string;
}

export interface AnalysisData {
  analysis: string;
  quarters_covered: string[];
}

// ---- Fetch functions ----

export async function searchCompanies(
  q: string
): Promise<CompanySearchResult[]> {
  const res = await fetch(`${BASE}/api/companies/search?q=${encodeURIComponent(q)}`);
  if (!res.ok) throw new Error(`Search failed: ${res.status}`);
  return res.json();
}

export async function getGrid(scrip: string): Promise<GridData> {
  const res = await fetch(`${BASE}/api/companies/${scrip}/grid`);
  if (!res.ok) throw new Error(`Grid load failed: ${res.status}`);
  return res.json();
}

export async function getAnalysis(scrip: string): Promise<AnalysisData> {
  const res = await fetch(`${BASE}/api/companies/${scrip}/analysis`);
  if (!res.ok) throw new Error(`Analysis load failed: ${res.status}`);
  return res.json();
}