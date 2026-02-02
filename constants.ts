import { Apparatus, Gender } from './types';

export const APPARATUS_MALE = [
  Apparatus.BODEN,
  Apparatus.PAUSCHENPFERD,
  Apparatus.RINGE,
  Apparatus.SPRUNG,
  Apparatus.BARREN,
  Apparatus.RECK
];

export const APPARATUS_FEMALE = [
  Apparatus.SPRUNG,
  Apparatus.STUFENBARREN,
  Apparatus.BALKEN,
  Apparatus.BODEN
];

// Mock PINs for the demo
export const AUTH_PINS = {
  ADMIN: '9999',
  JUDGE: '1234',
  COACH: '1111'
};

export const P_DEFAULTS: Record<string, number> = {
  'P1': 11, 'P2': 12, 'P3': 13, 'P4': 14, 'P5': 15, 
  'P6': 16, 'P7': 17, 'P8': 18, 'P9': 19
};