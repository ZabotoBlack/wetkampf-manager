// German wording and point formatting for the competition workflow screens.
// Points stay strings; sums are done in whole thousandths, never in floating point.
import type { StaffRole, WkClass, WkCompetition, WkEntry, WkPanel, WkProgram, WkStatus } from '../types';

export const ROLE_LABEL: Record<StaffRole, string> = {
  organiser: 'Wettkampfleitung',
  head_judge: 'Kampfrichtereinsatzleitung',
  appeals: 'Schiedsgericht',
  secretary: 'Rechenbüro',
};

export const PROGRAM_LABEL: Record<WkProgram, string> = {
  P_W: 'P-Stufen weiblich',
  P_M: 'P-Stufen männlich',
  KM_W: 'Kür modifiziert weiblich',
  KM_M: 'Kür modifiziert männlich',
};

export const STATUS_LABEL: Record<WkStatus, string> = {
  open: 'offen',
  confirmed: 'gewertet',
  not_started: 'nicht angetreten',
};

const ISSUE_LABEL: Record<string, string> = {
  BIRTH_YEAR_NOT_IN_CLASS: 'Jahrgang passt nicht zur Klasse',
  UNKNOWN_APPARATUS: 'Unbekanntes Gerät',
  APPARATUS_MISSING: 'Stufe fehlt',
  LEVEL_NOT_ALLOWED: 'Stufe in dieser Klasse nicht erlaubt',
};

export const issueText = (code: string, apparatus: string | null) =>
  `${ISSUE_LABEL[code] ?? code}${apparatus ? ` (${apparatus})` : ''}`;

export const gymnastsWord = (c: Pick<WkCompetition, 'gender'> | null | undefined, plural = true) =>
  c?.gender === 'M' ? 'Turner' : plural ? 'Turnerinnen' : 'Turnerin';

export const fullName = (e: Pick<WkEntry, 'first_name' | 'last_name'>) => `${e.first_name} ${e.last_name}`;

/** Kür classes have one Leistungsklasse for all apparatus; P-Stufen are chosen per apparatus. */
export const isKuer = (c: Pick<WkCompetition, 'classes'>, classCode: string) =>
  !!c.classes.find(x => x.code === classCode)?.program.startsWith('KM');

/** "Jg. 2014–2017", "Jg. 2010 und älter" … */
export const yearRange = (c: Pick<WkClass, 'jahrgang_min' | 'jahrgang_max'>, word = 'Jg.', none = 'alle Jahrgänge') => {
  const { jahrgang_min: min, jahrgang_max: max } = c;
  if (min && max) return min === max ? `${word} ${min}` : `${word} ${min}–${max}`;
  if (min) return `${word} ${min} und jünger`;
  if (max) return `${word} ${max} und älter`;
  return none;
};

/** "D1 (D1+E1)" when a seat holds several roles, else just "D1". */
export const seatLabel = (seat: string, roles: string[], joiner = '+') =>
  roles.length > 1 || roles[0] !== seat ? `${seat} (${roles.join(joiner)})` : seat;

export const seatSummary = (seats: Record<string, string[]>, separator = ' · ') =>
  Object.entries(seats).map(([seat, roles]) => seatLabel(seat, roles)).join(separator);

/** The E-judge roles a panel's seats cover, in order (E1 … E4). */
export const eRoles = (seats: Record<string, string[]>) => {
  const all = new Set(Object.values(seats).flat());
  return ['E1', 'E2', 'E3', 'E4'].filter(r => all.has(r));
};

/** The Durchgang numbers that have panels, ascending. */
export const durchgaenge = (panels: Pick<WkPanel, 'durchgang'>[]) =>
  [...new Set(panels.map(p => p.durchgang))].sort((a, b) => a - b);

// ---------------------------------------------------------------- points
const POINTS = /^(\d{1,3})(?:[.,](\d{0,3}))?$/;

/** "1,3" / "1.30" → 1300 (thousandths), or null if it is not a point value. */
export function toMilli(text: string | null | undefined): number | null {
  const m = POINTS.exec((text ?? '').trim());
  if (!m) return null;
  return Number(m[1]) * 1000 + Number((m[2] ?? '').padEnd(3, '0'));
}

/** 1300 → "1.300" (the backend's format). */
export const fromMilli = (milli: number) => `${Math.floor(milli / 1000)}.${String(milli % 1000).padStart(3, '0')}`;

/** Backend value → German display: "13.800" → "13,800"; fixed decimals optional. */
export function fmt(value: string | null | undefined, decimals?: number): string {
  if (value === null || value === undefined || value === '') return '–';
  const milli = toMilli(value);
  if (milli === null) return value;
  const text = fromMilli(milli);
  const [whole, frac] = text.split('.');
  const shown = decimals === undefined ? frac : frac.slice(0, decimals).padEnd(decimals, '0');
  return decimals === 0 ? whole : `${whole},${shown}`;
}

export const sumMilli = (values: string[]) => values.reduce((s, v) => s + (toMilli(v) ?? 0), 0);

/** E-deduction rule of the backend: 0.00–10.00 in steps of 0.05. */
export function deductionError(text: string): string | null {
  const milli = toMilli(text);
  if (milli === null) return 'Bitte eine Zahl eingeben, z. B. 1,3';
  if (milli > 10_000) return 'Höchstens 10,00';
  if (milli % 50 !== 0) return 'Nur Schritte von 0,05';
  return null;
}

// ---------------------------------------------------------------- dates
export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return '–';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' });
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '–';
  const d = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('de-DE', { dateStyle: 'medium' });
}

/** <input type="datetime-local"> value → ISO 8601 with this device's offset (the backend requires one). */
export function localToIso(local: string): string {
  const d = new Date(local);
  const offset = -d.getTimezoneOffset();
  const sign = offset >= 0 ? '+' : '-';
  const hh = String(Math.floor(Math.abs(offset) / 60)).padStart(2, '0');
  const mm = String(Math.abs(offset) % 60).padStart(2, '0');
  return `${local.length === 16 ? `${local}:00` : local}${sign}${hh}:${mm}`;
}

export function registrationState(c: WkCompetition): { open: boolean; text: string } {
  const deadline = new Date(c.registration_deadline);
  if (!c.registration_open) return { open: false, text: 'Meldung noch nicht geöffnet' };
  if (deadline.getTime() < Date.now()) return { open: false, text: `Meldeschluss war am ${fmtDateTime(c.registration_deadline)}` };
  return { open: true, text: `Meldeschluss: ${fmtDateTime(c.registration_deadline)}` };
}

// ---------------------------------------------------------------- errors
/** Message of a caught error (API errors are already translated). */
export const errorText = (err: unknown) => (err instanceof Error ? err.message : String(err));

const DETAILS: [RegExp, string][] = [
  [/^wrong PIN$/, 'Die PIN stimmt nicht.'],
  [/^wrong username or password$/, 'Benutzername oder Passwort ist falsch.'],
  [/^invalid invite link$/, 'Dieser Einladungslink ist ungültig oder wurde zurückgezogen.'],
  [/too many failed/, 'Zu viele Fehlversuche. Bitte ein paar Minuten warten.'],
  [/^not logged in$/, 'Bitte neu anmelden.'],
  [/^registration is closed$/, 'Die Meldung ist geschlossen.'],
  [/^registration is not open$/, 'Die Meldung ist noch nicht geöffnet.'],
  [/^performance is confirmed$/, 'Diese Wertung ist schon freigegeben.'],
  [/^performance is not_started$/, 'Als „nicht angetreten“ markiert.'],
  [/^E-marks are missing$/, 'Es fehlen noch E-Noten.'],
  [/^D-Note has not been entered$/, 'Die D-Note fehlt noch.'],
  [/^E-deduction must be/, 'Der Abzug muss zwischen 0,00 und 10,00 liegen (Schritte von 0,05).'],
  [/^seat session is not valid/, 'Dieser Platz wurde neu vergeben. Bitte mit der neuen PIN anmelden.'],
  [/^D-value of vault (\S+) is not defined yet/, 'Der D-Wert für Sprung $1 ist noch nicht festgelegt.'],
  [/^nobody is waiting/, 'An diesem Gerät wartet niemand mehr.'],
  [/^(a correction|an override) needs a reason$/, 'Bitte einen Grund angeben.'],
  [/^nothing to correct$/, 'Es wurde nichts geändert.'],
  [/^unsupported music format/, 'Bitte eine MP3-, WAV- oder M4A-Datei wählen.'],
  [/^file content is not a valid audio file$/, 'Die Datei ist keine gültige Audiodatei.'],
  [/^music file larger than/, 'Die Musikdatei ist zu groß (höchstens 15 MB).'],
  [/^competition id exists$/, 'Diese Kennung ist schon vergeben.'],
  [/^competition id:/, 'Kennung: 3–64 Zeichen, nur a–z, 0–9 und „-“.'],
  [/^username taken$/, 'Dieser Benutzername ist schon vergeben.'],
  [/^GTw panels have 1, 2 or 4 E-judges$/, 'Im weiblichen Turnen gibt es 1, 2 oder 4 E-Kampfrichter.'],
  [/^no ranked gymnasts for this selection$/, 'Für diese Auswahl gibt es noch keine Platzierten.'],
  [/^only published scores are corrected$/, 'Nur freigegebene Wertungen können korrigiert werden.'],
  [/^gymnast is not on any panel/, 'Diese Übung ist keinem Kampfgericht zugeordnet.'],
  [/^no paper panel/, 'Für diese Übung gibt es kein Papier-Kampfgericht.'],
  [/^competition state is reloading/, 'Der Server lädt gerade neu. Bitte gleich noch einmal versuchen.'],
  [/^session belongs to another competition$/, 'Diese Anmeldung gilt für einen anderen Wettkampf.'],
  [/requires one of|organiser only|not allowed|only$|not your panel|not a judge seat/,
    'Dafür fehlt die Berechtigung.'],
];

function translate(detail: string): string {
  for (const [pattern, text] of DETAILS) {
    const match = pattern.exec(detail);
    if (match) return text.replace(/\$(\d)/g, (_, i: string) => match[Number(i)] ?? '');
  }
  return detail;
}

export function germanError(status: number, body: unknown): string {
  if (status === 0) return 'Keine Verbindung zum Server. Bitte WLAN prüfen.';
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return translate(detail);
  if (body && typeof body === 'object' && !Array.isArray(body)) {
    const parts = Object.entries(body as Record<string, unknown>)
      .filter(([k]) => k !== 'code')
      .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(' ') : String(v)}`);
    if (parts.length) return parts.join(' · ');
  }
  if (status === 401) return 'Bitte neu anmelden.';
  if (status === 403) return 'Dafür fehlt die Berechtigung.';
  if (status === 404) return 'Nicht gefunden.';
  if (status === 413) return 'Die Datei ist zu groß.';
  if (status === 429) return 'Zu viele Versuche. Bitte ein paar Minuten warten.';
  if (status >= 500) return 'Fehler auf dem Server. Bitte noch einmal versuchen.';
  return `Fehler ${status}`;
}
