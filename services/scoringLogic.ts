import { Apparatus, Gender } from '../types';
import { APPARATUS_FEMALE, APPARATUS_MALE } from '../constants';

export const validateApparatus = (gender: Gender, apparatus: Apparatus): boolean => {
  if (gender === Gender.FEMALE) {
    return APPARATUS_FEMALE.includes(apparatus);
  } else {
    return APPARATUS_MALE.includes(apparatus);
  }
};

export const calculateFinalScore = (
  mode: 'P_STUFEN' | 'LK',
  dNote: number,
  eNote: number, // In P-Stufen this is total deductions usually, but simpler to treat as "Start - Abzug"
  deductions: number
): number => {
  if (mode === 'P_STUFEN') {
    // Mode A: Final = D-Note (Startwert) - Deductions (passed as deductions here)
    // In UI we might ask for "Startwert" and "Abzug"
    return Math.max(0, dNote - deductions);
  } else {
    // Mode B: LK
    // Final = D-Note + E-Note (10 - Abzug) - Neutral Deductions
    // But usually E-Note is entered directly (e.g. 8.5)
    // Formula from prompt: Final = D + E - Neutral
    return Math.max(0, dNote + eNote - deductions);
  }
};