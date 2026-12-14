// Thin API client. The token lives in localStorage for this prototype (wrapped: storage can be blocked).

const TOKEN_KEY = "ufir.token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: session-only sign-in */
  }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  if (res.status === 401) {
    setToken(null);
    if (!location.pathname.startsWith("/login")) location.assign("/login");
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = j.detail ?? msg;
    } catch {
      /* not json */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T,>(path: string) => request<T>("GET", path),
  post: <T,>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T,>(path: string, body: unknown) => request<T>("PUT", path, body),
  patch: <T,>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T,>(path: string) => request<T>("DELETE", path),
};

/** Send a file (a scanned paper) as a form upload, with the sign-in token. */
export async function upload<T>(path: string, file: Blob, filename: string): Promise<T> {
  const token = getToken();
  const fd = new FormData();
  fd.append("file", file, filename);
  const res = await fetch(`/api${path}`, { method: "POST", headers: token ? { Authorization: `Bearer ${token}` } : {}, body: fd });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      msg = (await res.json()).detail ?? msg;
    } catch {
      /* not json */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

/** Open a file the server holds (a scanned paper) in a new tab, with the sign-in token. */
export async function openFile(path: string) {
  const token = getToken();
  const res = await fetch(`/api${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  window.open(URL.createObjectURL(await res.blob()), "_blank");
}

/** Fetch a file the server keeps (a scan, a PDF page) with the sign-in token, as a URL the page can show. */
export async function fetchObjectUrl(path: string): Promise<string> {
  const token = getToken();
  const res = await fetch(`/api${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  return URL.createObjectURL(await res.blob());
}

/** A line the reader found: its text, how sure it was, and where it sits on the page
 *  ([left, top, right, bottom] as fractions of the page; null for a Word, Excel or text file). */
export interface LayoutLine { text: string; score: number; box: [number, number, number, number] | null }
export interface LayoutPage { lines: LayoutLine[] }

/** A handwritten or Telugu page as read by the AI model: the writing as on the paper, and checks on it. */
export interface AiReading {
  model: string; language: string; handwritten: boolean; original_text: string; english_lines: string[];
  unsure: { line: string; words: string[] }[]; unreadable: number; struck_out: string[]; note: string;
  figures_not_on_paper: string[];
}

export interface ScanReading {
  text: string; how: "ocr" | "pdf_text" | "ai_vision"; pages: number; lines: number; confidence: number | null;
  unsure_lines: string[]; telugu_characters: number; scan_id: string; filename: string; reading: FirReading;
  layout: LayoutPage[]; ai?: AiReading | null;
}
export interface Prefill { form: Record<string, unknown>; filled: string[]; check: string[] }

/** Fetch a file (for example a CSV report) with the sign-in token and hand it to the browser to save. */
export async function download(path: string, filename: string) {
  const token = getToken();
  const res = await fetch(`/api${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Which of the two data sets an officer account works in. They are never mixed. */
export interface DatasetInfo {
  id: "dept" | "sample";
  label: string;
  short: string;
  note: string;
}

export function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

// ---- Types (subset of the API responses used by the UI) ----

export interface User {
  username: string;
  full_name: string;
  role: "constable" | "station_officer" | "district_officer" | "state_admin";
  role_label: string;
  station_id: string | null;
  station: string | null;
  district_id: string | null;
  permissions: string[];
  dataset: DatasetInfo;
}

export interface RiskInfo {
  score: number;
  band: "high" | "medium" | "low";
  reasons: { feature: string; text: string; impact: number }[];
}

export interface CaseListItem {
  case_id: number;
  crime_key: string;
  crime_no: string;
  station_id: string;
  date: string;
  category: string;
  category_label: string;
  village: string | null;
  status: string | null;
  accused: number;
  has_documents: boolean;
  origin: "register" | "portal";
  entry_status: "draft" | "final" | null;
  charge: string | null;
}

export interface Highlight {
  start: number;
  end: number;
  kind: "person" | "seizure" | "vehicle" | "section";
  label: string;
  person_id?: number | null;
  confidence?: number;
  valid?: boolean;
}

export interface Suggestion {
  id: number;
  act_id: string;
  act: string;
  section: string;
  rank: number;
  score: number;
  rationale: string;
  title?: string;
  summary?: string;
  penalty?: string;
  source_url?: string;
  evidence?: { station_share: number | null; station_cases: number; state_share: number | null; state_cases: number };
  notes?: string[];
  consistency_note?: string;
  status: "pending" | "accepted" | "rejected";
  decided_by?: string | null;
  generated_by: string;
}

export type DraftKind =
  | "chargesheet" | "case_diary" | "fir" | "notice_35_3" | "arrest_grounds" | "arrest_intimation"
  | "remand_report" | "lab_letter";

export interface CaseEvent {
  id: number;
  date: string;
  kind: string;
  label: string;
  accused_no: number | null;
  detail: string | null;
  amount: number | null;
  by: string;
}

/** A sections suggestion for a case being registered (not yet saved). */
export interface ChargeSuggestion {
  rank: number;
  kind: "charge" | "section";
  charge: string;
  score: number;
  sections: { act_id: string; act: string; section: string; title: string | null; summary?: string | null; penalty?: string | null; source_url?: string | null; verified: boolean }[];
  rules: string[];
  station_cases: number;
  station_share: number | null;
  all_cases: number;
  all_share: number | null;
  why: string;
  consistency_note?: string;
}

/** What the FIR reader found in pasted text. Spans are character positions in that text. */
export interface FirReading {
  official_format: boolean;
  form: {
    fields: Record<string, string | null>;
    contents: string | null;
    blank_items: { item: number; name: string; required: boolean }[];
    missing_required: string[];
  } | null;
  crime_no: string | null;
  date: string | null;
  place: string | null;
  accused: { accused_no: number | null; name: string; alias: string | null; father: string | null; age: number | null; village: string | null; span: [number, number] | null }[];
  seizures: { item: string; quantity: number; unit: string; raw: string; span: [number, number] }[];
  vehicles: { registration: string; raw: string; span: [number, number] }[];
  sections: { act: string; section: string; span: [number, number]; in_catalogue: boolean }[];
  /** Summary, questions and next steps by fixed rules; absent if they could not be worked out. */
  guidance?: import("./components/Guidance").Guidance | null;
}

export interface Draft {
  id: number;
  kind: "summary" | DraftKind;
  /** Set on forms addressed to one accused (notice, grounds of arrest, arrest intimation). */
  accused_no: number | null;
  text: string;
  original: string;
  edited: boolean;
  generated_by: string;
  created_at: string;
  updated_by?: string | null;
}

export interface Accused {
  person_id: number | null;
  accused_no: number | null;
  display_name: string;
  names_in_records: string[];
  father: string | null;
  age: number | null;
  village: string | null;
  phone: string | null;
  case_count: number;
  network_id: number | null;
  risk: RiskInfo | null;
  mention_id?: number;
  alias?: string | null;
  address?: string | null;
  occupation?: string | null;
  status?: "arrested" | "to_be_arrested" | "notice_issued" | null;
  status_label?: string | null;
  arrested_on?: string | null;
}

export interface CaseDetail {
  case: {
    id: number;
    crime_key: string;
    crime_no: string;
    station: string;
    station_id: string;
    district: string;
    registered_on: string;
    category: string;
    category_label: string;
    place_text: string;
    village: { id: string; name: string; name_te: string | null; lat: number; lon: number } | null;
    status: string | null;
    brief: string | null;
    dataset: DatasetInfo;
    origin: "register" | "portal";
    entry_status: "draft" | "final" | null;
    sample: boolean;
    sections_text: string | null;
    charge_text: string | null;
    detected_by: string | null;
    vehicles_count: number;
    rules: string[] | null;
    accused_note: string | null;
    volumes: { litres: number | null; kgs: number | null; nos: number | null } | null;
    created_by: string | null;
    finalised_by: string | null;
    finalised_at: string | null;
    can_edit_entry: boolean;
  };
  events: CaseEvent[];
  accused: Accused[];
  seizures: { item: string; text: string; quantity: number; unit: string }[];
  vehicles: { registration: string; cases_with_this_vehicle: number }[];
  sections: { act_id: string; act: string; section: string; title: string | null; source: string; valid: boolean; source_url?: string }[];
  documents: { id: number; external_id: string; doc_type: string; doc_date: string; language: string; text: string; extracted_by: string | null; sha256?: string; title?: string | null; highlights: Highlight[] }[];
  suggestions: Suggestion[];
  drafts: Draft[];
  timeline: { date: string; event: string; detail?: string | null; kind: string; document_id?: number }[];
  gaps: string[];
  linked_cases: { case_id: number; crime_key: string; date: string; category: string; via: { type: string; label: string; person_id?: number }[] }[];
}

export interface GraphElements {
  elements: { data: Record<string, unknown> }[];
}
