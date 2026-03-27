import { Gymnast, Team, Gender, Score, Apparatus } from '../types';

export const MOCK_TEAMS: Team[] = [
  { id: 't1', name: 'TV Watzenborn 1', club: 'TV Watzenborn', gymnastIds: ['g1', 'g2', 'g3', 'g4'] },
  { id: 't2', name: 'TSG Gießen 2', club: 'TSG Gießen', gymnastIds: ['g5', 'g6', 'g7'] }
];

export const MOCK_GYMNASTS: Gymnast[] = [
  { id: 'g1', name: 'Lisa Müller', gender: Gender.FEMALE, teamId: 't1', club: 'TV Watzenborn', birthYear: 2010, licenseNumber: '123456', competitionClass: 'LK 2' },
  { id: 'g2', name: 'Anna Schmidt', gender: Gender.FEMALE, teamId: 't1', club: 'TV Watzenborn', birthYear: 2011, licenseNumber: '123457', competitionClass: 'LK 2' },
  { id: 'g3', name: 'Marie Klein', gender: Gender.FEMALE, teamId: 't1', club: 'TV Watzenborn', birthYear: 2009, licenseNumber: '123458', competitionClass: 'LK 2' },
  { id: 'g4', name: 'Sophie Weber', gender: Gender.FEMALE, teamId: 't1', club: 'TV Watzenborn', birthYear: 2010, licenseNumber: '123459', competitionClass: 'LK 2' },
  { id: 'g5', name: 'Max Mustermann', gender: Gender.MALE, teamId: 't2', club: 'TSG Gießen', birthYear: 2008, licenseNumber: '987654', competitionClass: 'LK 1' },
  { id: 'g6', name: 'Felix Stark', gender: Gender.MALE, teamId: 't2', club: 'TSG Gießen', birthYear: 2009, licenseNumber: '987655', competitionClass: 'LK 1' },
  { id: 'g7', name: 'Leon Wolf', gender: Gender.MALE, teamId: 't2', club: 'TSG Gießen', birthYear: 2008, licenseNumber: '987656', competitionClass: 'LK 1' },
];

export const MOCK_SCORES: Score[] = [
  { id: 's1', gymnastId: 'g1', apparatus: Apparatus.BODEN, dNote: 16.0, eNote: 0, neutralDeductions: 1.5, finalScore: 14.5, timestamp: Date.now() },
  { id: 's2', gymnastId: 'g2', apparatus: Apparatus.BODEN, dNote: 15.0, eNote: 0, neutralDeductions: 2.0, finalScore: 13.0, timestamp: Date.now() },
  { id: 's3', gymnastId: 'g5', apparatus: Apparatus.RECK, dNote: 4.5, eNote: 8.2, neutralDeductions: 0.0, finalScore: 12.7, timestamp: Date.now() },
];