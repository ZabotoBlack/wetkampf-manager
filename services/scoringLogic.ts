import { Apparatus, Gender } from '../types';
import { APPARATUS_FEMALE, APPARATUS_MALE } from '../constants';

export const validateApparatus = (gender: Gender, apparatus: Apparatus): boolean => {
  if (gender === Gender.FEMALE) {
    return APPARATUS_FEMALE.includes(apparatus);
  } else {
    return APPARATUS_MALE.includes(apparatus);
  }
};

export const calculateAverageENote = (eNotes: number[]): number => {
  if (eNotes.length === 0) return 0;
  if (eNotes.length === 1) return eNotes[0];
  if (eNotes.length === 2) return (eNotes[0] + eNotes[1]) / 2;
  
  const sorted = [...eNotes].sort((a, b) => a - b);
  
  if (eNotes.length === 3) {
    return (sorted[0] + sorted[1] + sorted[2]) / 3;
  }
  
  if (eNotes.length === 4) {
    // Drop highest and lowest
    return (sorted[1] + sorted[2]) / 2;
  }
  
  if (eNotes.length === 5) {
    // Drop highest and lowest
    return (sorted[1] + sorted[2] + sorted[3]) / 3;
  }
  
  if (eNotes.length >= 6) {
    // Drop 2 highest and 2 lowest
    const middle = sorted.slice(2, sorted.length - 2);
    return middle.reduce((a, b) => a + b, 0) / middle.length;
  }
  
  return 0;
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