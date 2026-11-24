// Client of the competition workflow API (/api/v2). Payloads are used as the backend sends
// them (see the Wk* types in types.ts); error messages are translated in wkText.ts.
import { germanError } from './wkText';
import type {
  WkAuditEntry, WkCertificateLayout, WkCompetition, WkCompetitionListItem, WkEntry, WkEvent,
  WkImportResult, WkInvite, WkJudge, WkMe, WkPanel, WkPanelDetail, WkPerformance, WkQuota, WkResultRow,
  WkScore, WkTemplate, WkTitle,
} from '../types';

export class WkError extends Error {
  constructor(public status: number, public code: string | undefined, message: string, public body?: unknown) {
    super(message);
  }
  get offline(): boolean {
    return this.status === 0;
  }
}

type Body = Record<string, unknown> | unknown[];

const cookie = (name: string) => document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]+)`))?.[1] ?? null;

/** Requests carry the session cookie; mutating ones also the CSRF token (cookie ``csrftoken``,
 *  set by GET /api/auth/csrf when missing). */
async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const method = init.method ?? 'GET';
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  let response: Response;
  try {
    if (method !== 'GET') {
      if (!cookie('csrftoken')) await fetch('/api/auth/csrf', { credentials: 'include' });
      const token = cookie('csrftoken');
      if (token) headers.set('X-CSRFToken', decodeURIComponent(token));
    }
    response = await fetch(`/api/v2/${path}`, { ...init, method, headers, credentials: 'include' });
  } catch {
    throw new WkError(0, 'NETWORK', germanError(0, null));
  }
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    const code = (body as { code?: string } | null)?.code;
    throw new WkError(response.status, code, germanError(response.status, body), body);
  }
  return response;
}

async function json<T>(path: string, method = 'GET', body?: Body): Promise<T> {
  const init: RequestInit = { method };
  if (body !== undefined) init.body = JSON.stringify(body);
  const response = await call(path, init);
  return (await response.json()) as T;
}

async function upload<T>(path: string, method: string, file: Blob): Promise<T> {
  const response = await call(path, {
    method,
    body: file,
    headers: { 'Content-Type': file.type || 'application/octet-stream' },
  });
  return (await response.json()) as T;
}

/** Fetches a file (with the session cookie) and hands it to the browser as a download. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const response = await call(path);
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export const musicUrl = (cid: string, eid: string) =>
  `/api/v2/competitions/${encodeURIComponent(cid)}/entries/${encodeURIComponent(eid)}/music`;

const c = (cid: string) => `competitions/${encodeURIComponent(cid)}`;
const perf = (cid: string, eid: string, apparatus: string) =>
  `${c(cid)}/performances/${encodeURIComponent(eid)}/${encodeURIComponent(apparatus)}`;
/** Query string without empty values: {a: 1, b: ''} -> "?a=1". */
export const q = (params: Record<string, string | number | boolean | undefined | null>) => {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') s.set(k, String(v));
  const text = s.toString();
  return text ? `?${text}` : '';
};

export const wk = {
  // ----- sessions
  async me(): Promise<WkMe | null> {
    try {
      return await json<WkMe>('auth/me');
    } catch (err) {
      if (err instanceof WkError && (err.status === 401 || err.status === 403)) return null;
      throw err;
    }
  },
  staffLogin: (username: string, password: string) =>
    json<{ kind: 'staff'; role: string; name: string }>('auth/staff', 'POST', { username, password }),
  clubLogin: (token: string) =>
    json<{ kind: 'club'; club: string; competition_id: string }>('auth/club', 'POST', { token }),
  seatLogin: (competition_id: string, pin: string) =>
    json<{ kind: 'seat'; panel: string; seat: string; apparatus: string }>('auth/seat', 'POST', { competition_id, pin }),
  logout: () => json<{ ok: true }>('auth/logout', 'POST', {}),
  createStaff: (username: string, password: string, role: string) =>
    json<{ username: string; role: string }>('staff', 'POST', { username, password, role }),

  // ----- competitions
  publicCompetitions: () => json<WkCompetitionListItem[]>('public/competitions'),
  competitions: () => json<WkCompetitionListItem[]>('competitions'),
  templates: () => json<WkTemplate[]>('competition-templates'),
  createCompetition: (body: { config_yaml: string; registration_deadline: string; id?: string; name?: string;
    date?: string }) => json<{ id: string; name: string }>('competitions', 'POST', body),
  competition: (cid: string) => json<WkCompetition>(c(cid)),
  openRegistration: (cid: string) => json(`${c(cid)}/registration/open`, 'POST', {}),
  invites: (cid: string) => json<WkInvite[]>(`${c(cid)}/club-invites`),
  invite: (cid: string, club: string) => json<{ club: string; token: string }>(`${c(cid)}/club-invites`, 'POST',
    { club }),
  revokeInvite: (cid: string, club: string) => json<{ revoked: number }>(`${c(cid)}/club-invites/revoke`, 'POST',
    { club }),

  // ----- registration
  entries: (cid: string, issuesOnly = false) => json<WkEntry[]>(`${c(cid)}/entries${q({ issues: issuesOnly || null })}`),
  addEntry: (cid: string, body: { club: string; first_name: string; last_name: string; birth_year: number;
    class_code: string; levels: Record<string, string> }) => json<WkEntry>(`${c(cid)}/entries`, 'POST', body),
  updateLevels: (cid: string, eid: string, levels: Record<string, string>) =>
    json<WkEntry>(`${c(cid)}/entries/${encodeURIComponent(eid)}/levels`, 'PUT', { levels }),
  withdraw: (cid: string, eid: string) => json(`${c(cid)}/entries/${encodeURIComponent(eid)}`, 'DELETE'),
  override: (cid: string, eid: string, code: string, apparatus: string | null, reason: string) =>
    json<WkEntry>(`${c(cid)}/entries/${encodeURIComponent(eid)}/overrides`, 'POST', { code, apparatus, reason }),
  uploadMusic: (cid: string, eid: string, file: File) =>
    upload<{ music: string }>(`${c(cid)}/entries/${encodeURIComponent(eid)}/music${q({ filename: file.name })}`,
      'PUT', file),
  judges: (cid: string) => json<WkJudge[]>(`${c(cid)}/judges`),
  addJudge: (cid: string, body: { club: string; name: string; area: string; license: string;
    excluded_apparatus: string | null }) => json<WkJudge>(`${c(cid)}/judges`, 'POST', body),
  quota: (cid: string) => json<Record<string, WkQuota>>(`${c(cid)}/judge-quota`),
  assignStartNumbers: (cid: string) => json(`${c(cid)}/start-numbers`, 'POST', {}),
  riegen: (cid: string, maxSize: number) => json<string[][]>(`${c(cid)}/riegen${q({ max_size: maxSize })}`),
  importEntries: (cid: string, file: File) => upload<WkImportResult>(`${c(cid)}/entries-import`, 'POST', file),

  // ----- panels
  panels: (cid: string) => json<WkPanel[]>(`${c(cid)}/panels`),
  panel: (cid: string, pid: string) => json<WkPanelDetail>(`${c(cid)}/panels/${encodeURIComponent(pid)}`),
  createPanel: (cid: string, body: { apparatus: string; durchgang: number; seats: Record<string, string[]>;
    mode: 'devices' | 'paper' }) => json<{ panel: string }>(`${c(cid)}/panels`, 'POST', body),
  setStartOrder: (cid: string, pid: string, entry_ids: string[]) =>
    json(`${c(cid)}/panels/${encodeURIComponent(pid)}/start-order`, 'PUT', { entry_ids }),
  issuePins: (cid: string, pid: string, seat?: string) =>
    json<{ pins: Record<string, string> }>(`${c(cid)}/panels/${encodeURIComponent(pid)}/pins`, 'POST',
      seat ? { seat } : {}),
  defer: (cid: string, pid: string, entry_id: string) =>
    json(`${c(cid)}/panels/${encodeURIComponent(pid)}/defer`, 'POST', { entry_id }),
  notStarted: (cid: string, pid: string, entry_id: string) =>
    json(`${c(cid)}/panels/${encodeURIComponent(pid)}/not-started`, 'POST', { entry_id }),
  startSignal: (cid: string, pid: string) => json(`${c(cid)}/panels/${encodeURIComponent(pid)}/start-signal`,
    'POST', {}),

  // ----- performances
  performance: (cid: string, eid: string, apparatus: string, attempt = 1) =>
    json<WkPerformance>(`${perf(cid, eid, apparatus)}${q({ attempt })}`),
  submitE: (cid: string, eid: string, apparatus: string, deduction: string, attempt: number, key: string) =>
    json(`${perf(cid, eid, apparatus)}/e-marks`, 'POST', { deduction, attempt, key }),
  setPDifficulty: (cid: string, eid: string, apparatus: string, level: string, wde: string[], attempt: number) =>
    json(`${perf(cid, eid, apparatus)}/p-difficulty`, 'PUT', { level, wde, attempt }),
  setVault: (cid: string, eid: string, code: string, attempt: number) =>
    json(`${perf(cid, eid, 'Sprung')}/vault`, 'PUT', { code, attempt }),
  setD: (cid: string, eid: string, apparatus: string, value: string, attempt: number) =>
    json(`${perf(cid, eid, apparatus)}/d`, 'PUT', { value, attempt }),
  setNeutral: (cid: string, eid: string, apparatus: string, value: string, attempt: number) =>
    json(`${perf(cid, eid, apparatus)}/neutral`, 'PUT', { value, attempt }),
  confirm: (cid: string, eid: string, apparatus: string) =>
    json<WkScore>(`${perf(cid, eid, apparatus)}/confirm`, 'POST', {}),
  paperEntry: (cid: string, eid: string, apparatus: string, body: { e_marks: Record<string, string>;
    d: string | null; neutral: string | null; attempt: number }) =>
    json(`${perf(cid, eid, apparatus)}/paper-entry`, 'POST', body),
  correct: (cid: string, eid: string, apparatus: string, body: { reason: string; attempt: number;
    d?: string | null; neutral?: string | null; e_marks?: Record<string, string> | null }) =>
    json<WkScore>(`${perf(cid, eid, apparatus)}/corrections`, 'POST', body),
  audit: (cid: string, eid: string, apparatus: string) => json<WkAuditEntry[]>(`${perf(cid, eid, apparatus)}/audit`),

  // ----- live, results, print
  events: (cid: string, cursor: number) => json<{ events: WkEvent[]; cursor: number }>(
    `${c(cid)}/events${q({ cursor })}`),
  latestCursor: async (cid: string) => (await json<{ cursor: number }>(`${c(cid)}/events?latest=1`)).cursor,
  results: (cid: string, classCode: string) => json<WkResultRow[]>(`${c(cid)}/results/${encodeURIComponent(classCode)}`),
  title: (cid: string, name: string) => json<WkTitle>(`${c(cid)}/titles/${encodeURIComponent(name)}`),
  layout: (cid: string) => json<WkCertificateLayout>(`${c(cid)}/certificate-layout`),
  setLayout: (cid: string, layout: WkCertificateLayout) =>
    json<WkCertificateLayout>(`${c(cid)}/certificate-layout`, 'PUT', layout as unknown as Body),

  // ----- file paths (for downloadFile)
  files: {
    entryTemplate: (cid: string) => `${c(cid)}/entry-template.xlsx`,
    results: (cid: string, classes?: string) => `${c(cid)}/results.xlsx${q({ classes })}`,
    certificates: (cid: string, o: { classes?: string; max_place?: number; provisional?: boolean }) =>
      `${c(cid)}/certificates.pdf${q({ classes: o.classes, max_place: o.max_place, provisional: o.provisional || null })}`,
    calibration: (cid: string) => `${c(cid)}/certificates-calibration.pdf`,
    export: (cid: string) => `${c(cid)}/export`,
  },
};

/** A random key for re-sending the same E-mark after a network drop (works without HTTPS). */
export function randomKey(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
}
