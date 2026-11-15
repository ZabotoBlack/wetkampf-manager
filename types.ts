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