export enum UserRole {
  ADMIN = 'ADMIN',
  JUDGE = 'JUDGE',
  COACH = 'COACH'
}

export enum Gender {
  MALE = 'M',
  FEMALE = 'F'
}

export enum CompetitionMode {
  P_STUFEN = 'P_STUFEN',
  LK = 'LK'
}

export enum Apparatus {
  BODEN = 'Boden',
  PAUSCHENPFERD = 'Pauschenpferd',
  RINGE = 'Ringe',
  SPRUNG = 'Sprung',
  BARREN = 'Barren',
  RECK = 'Reck',
  STUFENBARREN = 'Stufenbarren',
  BALKEN = 'Balken'
}

export interface Club {
  id: string;
  name: string;
}

export interface CompetitionSummary {
  id: string;
  name: string;
}

export interface Squad {
  id: string;
  name: string;
  startingApparatus: Apparatus | string;
}

export interface Gymnast {
  id: string;
  name: string;
  gender: Gender;
  teamId: string;
  club: string;
  birthYear?: number;
  licenseNumber?: string;
  competitionClass?: string;
  squadId?: string;
}

export interface Team {
  id: string;
  name: string;
  club: string;
  gymnastIds: string[];
}

export interface Score {
  id: string;
  gymnastId: string;
  apparatus: Apparatus;
  dNote: number; // Difficulty / Startwert
  eNote: number; // Execution / Ausführung
  neutralDeductions: number; // Abzüge
  finalScore: number;
  timestamp: number;
}

export interface Element {
  id: string;
  name: string;
  difficulty: 'A' | 'B' | 'C';
  value: number;
}

// ---------- Competition workflow (/api/v2) ----------
// Point values are strings ("13.800") exactly as the backend sends them; they are never
// turned into floating-point numbers for calculation. Formatting is in services/wkText.ts.

export type WkKind = 'staff' | 'club' | 'seat';
export type StaffRole = 'organiser' | 'head_judge' | 'appeals' | 'secretary';
export type WkProgram = 'P_W' | 'P_M' | 'KM_W' | 'KM_M';
export type WkStatus = 'open' | 'confirmed' | 'not_started';

export interface WkMe {
  kind: WkKind;
  competition_id: string | null;
  role: StaffRole | 'club' | 'judge';
  name: string;
  club: string | null;
  panel: string | null;
  seat: string | null;
  apparatus: string | null;
  roles: string[];
}

export interface WkClass {
  code: string;
  program: WkProgram;
  level: string | null;
  jahrgang_min: number | null;
  jahrgang_max: number | null;
  levels: Record<string, string[]>;
}

export interface WkCompetition {
  id: string;
  name: string;
  season: number;
  gender: 'F' | 'M';
  ruleset: string;
  apparatus: string[];
  date: string | null;
  registration_deadline: string;
  registration_open: boolean;
  vaults: Record<string, string | null>;
  classes: WkClass[];
  titles: Record<string, string[][]>;
}

export interface WkCompetitionListItem {
  id: string;
  name: string;
  registration_deadline?: string;
}

export interface WkTemplate {
  key: string;
  id: string;
  name: string;
  date: string | null;
  config_yaml: string;
}

export interface WkIssue {
  code: string;
  apparatus: string | null;
  message: string;
}

export interface WkEntry {
  id: string;
  club: string;
  first_name: string;
  last_name: string;
  birth_year: number;
  class_code: string;
  levels: Record<string, string>;
  late: boolean;
  issues: WkIssue[];
  music: string | null;
  start_number: number | null;
}

export interface WkJudge {
  id: string;
  club: string;
  name: string;
  area: string;
  license: string;
  excluded_apparatus: string | null;
}

export interface WkQuota {
  required: number;
  registered: number;
  fulfilled: boolean;
}

export interface WkInvite {
  club: string;
  revoked: boolean;
  created_at: string;
}

export interface WkPanel {
  id: string;
  apparatus: string;
  durchgang: number;
  mode: 'devices' | 'paper';
  seats: Record<string, string[]>;
  start_order: string[];
  current: string | null;
}

export interface WkGymnast {
  entry_id: string;
  name: string;
  club: string;
  start_number: number | null;
  class_code: string;
  level: string | null;
  status: WkStatus;
}

export interface WkPanelDetail extends Omit<WkPanel, 'current'> {
  current: WkGymnast | null;
  queue: WkGymnast[];
}

export interface WkDifficulty {
  level: string | null;
  wde: string;
  vault: string | null;
  d: string | null;
}

export interface WkPerformance {
  status: WkStatus;
  marks: Record<string, string>;
  missing: string[];
  d: string | null;
  neutral: string;
  e: string | null;
  final: string | null;
  warnings: string[];
  difficulty?: WkDifficulty;
}

export interface WkScore {
  d: string;
  e: string;
  neutral: string;
  final: string;
}

export interface WkEvent {
  seq: number;
  type: 'current_changed' | 'mark_received' | 'score_published' | 'score_corrected' | 'start_signal' | string;
  panel: string | null;
  entry_id: string | null;
  data: Record<string, unknown>;
}

export interface WkResultRow {
  entry_id: string;
  place: number;
  total: string;
  scores: Record<string, string>;
  complete: boolean;
  club: string;
  name: string;
}

export interface WkTitle {
  holders: string[];
  level_index: number | null;
  tie: boolean;
}

export interface WkAuditEntry {
  at: string;
  actor: string;
  role: string;
  action: string;
  entry_id: string | null;
  apparatus: string | null;
  field: string | null;
  old: unknown;
  new: unknown;
  reason: string | null;
}

export interface WkRowError {
  row: number;
  column: string | null;
  message: string;
}

export interface WkImportResult {
  created: WkEntry[];
  skipped: number[];
  errors: WkRowError[];
}

export interface WkFieldPosition {
  x_mm: string;
  y_mm: string;
  size_pt: number;
  align: 'left' | 'center' | 'right';
}

export interface WkCertificateLayout {
  page_width_mm: string;
  page_height_mm: string;
  fields: Record<string, WkFieldPosition>;
}
