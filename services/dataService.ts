import { Gymnast, Score, Team, Squad } from '../types';
import { MOCK_GYMNASTS, MOCK_SCORES, MOCK_TEAMS } from './mockData';

// Helper to get auth headers
const getAuthHeaders = () => {
  const token = localStorage.getItem('jwt_token');
  return {
    'Content-Type': 'application/json',
    ...(token ? { 'Authorization': `Bearer ${token}` } : {})
  };
};

let scores: Score[] = [...MOCK_SCORES];
let teams: Team[] = [...MOCK_TEAMS];
let gymnasts: Gymnast[] = [...MOCK_GYMNASTS];
let squads: Squad[] = [
  { id: 'sq1', name: 'Riege 1', startingApparatus: 'Boden' },
  { id: 'sq2', name: 'Riege 2', startingApparatus: 'Sprung' }
];

export const getSquads = async (): Promise<Squad[]> => {
  return Promise.resolve(squads);
};

export const createSquad = async (name: string, startingApparatus: string): Promise<Squad> => {
  const newSquad: Squad = {
    id: Math.random().toString(36).substr(2, 9),
    name,
    startingApparatus
  };
  squads.push(newSquad);
  return Promise.resolve(newSquad);
};

export const assignGymnastToSquad = async (gymnastId: string, squadId: string): Promise<void> => {
  const gymnast = gymnasts.find(g => g.id === gymnastId);
  if (gymnast) {
    gymnast.squadId = squadId;
  }
  return Promise.resolve();
};

export const getGymnasts = async (): Promise<Gymnast[]> => {
  try {
    const response = await fetch('/gymnasts', { headers: getAuthHeaders() });
    if (response.ok) {
      const data = await response.json();
      // Map backend model to frontend model
      return data.map((g: any) => ({
        id: g.id.toString(),
        name: g.name,
        gender: g.gender,
        teamId: g.team_id.toString(),
        club: 'Unknown', // Need to fetch club
        birthYear: g.birth_year,
        licenseNumber: g.license_number,
        competitionClass: g.competition_class
      }));
    }
  } catch (e) {
    console.error("Failed to fetch gymnasts, falling back to mock", e);
  }
  return Promise.resolve(gymnasts);
};

export const getTeams = async (): Promise<Team[]> => {
  try {
    const response = await fetch('/teams', { headers: getAuthHeaders() });
    if (response.ok) {
      const data = await response.json();
      return data.map((t: any) => ({
        id: t.id.toString(),
        name: t.name,
        club: t.club_id.toString(),
        gymnastIds: [] // Would need to fetch gymnasts for this team
      }));
    }
  } catch (e) {
    console.error("Failed to fetch teams, falling back to mock", e);
  }
  return Promise.resolve(teams);
};

export const getScores = async (): Promise<Score[]> => {
  try {
    const response = await fetch('/scores', { headers: getAuthHeaders() });
    if (response.ok) {
      const data = await response.json();
      return data.map((s: any) => ({
        id: s.id.toString(),
        gymnastId: s.gymnast_id.toString(),
        apparatus: s.apparatus,
        dNote: s.d_note,
        eNote: s.e_note,
        neutralDeductions: s.neutral_deductions,
        finalScore: s.final_score,
        timestamp: Date.now() // Backend doesn't have timestamp yet
      }));
    }
  } catch (e) {
    console.error("Failed to fetch scores, falling back to mock", e);
  }
  return Promise.resolve(scores);
};

export const submitScore = async (newScore: Score): Promise<void> => {
  try {
    const response = await fetch('/scores', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        gymnast_id: parseInt(newScore.gymnastId),
        apparatus: newScore.apparatus,
        d_note: newScore.dNote,
        e_note: newScore.eNote,
        neutral: newScore.neutralDeductions
      })
    });
    
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to submit score');
    }
    
    // Also update local mock state for immediate UI updates if backend fails later
    scores = [...scores.filter(s => !(s.gymnastId === newScore.gymnastId && s.apparatus === newScore.apparatus)), newScore];
    return Promise.resolve();
  } catch (e) {
    console.error("Failed to submit score to backend, falling back to mock", e);
    scores = [...scores.filter(s => !(s.gymnastId === newScore.gymnastId && s.apparatus === newScore.apparatus)), newScore];
    return Promise.resolve();
  }
};

export const getRankings = async (topN: number) => {
  // Fetch latest data
  const currentScores = await getScores();
  const currentGymnasts = await getGymnasts();

  // Logic to calculate rankings
  // 1. Group scores by gymnast
  const gymnastScores: Record<string, number> = {};
  currentScores.forEach(s => {
    if (!gymnastScores[s.gymnastId]) gymnastScores[s.gymnastId] = 0;
    gymnastScores[s.gymnastId] += s.finalScore;
  });

  // 2. Map to ranking objects
  const rankingList = currentGymnasts.map(g => ({
    ...g,
    totalScore: gymnastScores[g.id] || 0
  })).sort((a, b) => b.totalScore - a.totalScore);

  return rankingList;
};

export const getTeamRankings = async (topN: number) => {
  // Fetch latest data
  const currentScores = await getScores();
  const currentGymnasts = await getGymnasts();
  const currentTeams = await getTeams();

  // Team Ranking: Sum of Top N scores PER APPARATUS per team
  
  // 1. Group scores by team and apparatus
  // teamId -> apparatus -> array of scores
  const teamApparatusScores: Record<string, Record<string, number[]>> = {};
  
  currentTeams.forEach(t => {
    teamApparatusScores[t.id] = {};
  });

  currentScores.forEach(s => {
    const gymnast = currentGymnasts.find(g => g.id === s.gymnastId);
    if (!gymnast) return;
    
    const teamId = gymnast.teamId;
    if (!teamApparatusScores[teamId]) {
      teamApparatusScores[teamId] = {};
    }
    if (!teamApparatusScores[teamId][s.apparatus]) {
      teamApparatusScores[teamId][s.apparatus] = [];
    }
    
    teamApparatusScores[teamId][s.apparatus].push(s.finalScore);
  });

  // 2. Calculate total team score
  const teamResults = currentTeams.map(team => {
    let totalTeamScore = 0;
    const apparatusScores = teamApparatusScores[team.id] || {};
    
    // For each apparatus, sort scores desc, take top N, and sum
    Object.keys(apparatusScores).forEach(app => {
      const sortedScores = apparatusScores[app].sort((a, b) => b - a);
      const topScores = sortedScores.slice(0, topN);
      const appSum = topScores.reduce((sum, val) => sum + val, 0);
      totalTeamScore += appSum;
    });

    return {
      ...team,
      totalScore: totalTeamScore
    };
  }).sort((a, b) => b.totalScore - a.totalScore);

  return teamResults;
};

// Admin Functions
export const createCompetition = async (name: string): Promise<void> => {
  try {
    const response = await fetch('/competitions', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ name })
    });
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to create competition');
    }
  } catch (e) {
    console.error("Failed to create competition", e);
    throw e;
  }
};

export const createTeam = async (name: string, club: string): Promise<Team> => {
  try {
    // First, ensure club exists or create it. For simplicity, we just pass club_id = 1 for now,
    // or we'd need a club creation endpoint call here.
    // Assuming club is a string name, we might need to create it first.
    // Let's just pass a dummy club_id and competition_id for now as the backend requires them.
    const response = await fetch('/teams', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ 
        name,
        club_id: 1, // Mock
        competition_id: 1 // Mock
      })
    });
    
    if (response.ok) {
      const data = await response.json();
      return {
        id: data.id.toString(),
        name: data.name,
        club: club, // Keep the string name for frontend
        gymnastIds: []
      };
    } else {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to create team');
    }
  } catch (e) {
    console.error("Failed to create team", e);
    // Fallback to mock
    const newTeam: Team = {
      id: Math.random().toString(36).substr(2, 9),
      name,
      club,
      gymnastIds: []
    };
    teams.push(newTeam);
    return Promise.resolve(newTeam);
  }
};

export const createGymnast = async (gymnast: Omit<Gymnast, 'id'>): Promise<Gymnast> => {
  try {
    const response = await fetch('/gymnasts', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        name: gymnast.name,
        gender: gymnast.gender,
        team_id: parseInt(gymnast.teamId),
        birth_year: gymnast.birthYear,
        license_number: gymnast.licenseNumber,
        competition_class: gymnast.competitionClass
      })
    });
    
    if (response.ok) {
      const data = await response.json();
      return {
        id: data.id.toString(),
        name: data.name,
        gender: data.gender,
        teamId: data.team_id.toString(),
        club: gymnast.club,
        birthYear: data.birth_year,
        licenseNumber: data.license_number,
        competitionClass: data.competition_class
      };
    } else {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to create gymnast');
    }
  } catch (e) {
    console.error("Failed to create gymnast", e);
    // Fallback to mock
    const newGymnast: Gymnast = {
      ...gymnast,
      id: Math.random().toString(36).substr(2, 9)
    };
    gymnasts.push(newGymnast);
    
    // Add to team
    const team = teams.find(t => t.id === gymnast.teamId);
    if (team) {
      team.gymnastIds.push(newGymnast.id);
    }
    
    return Promise.resolve(newGymnast);
  }
};

export const importData = async (file: File): Promise<void> => {
  console.log('Importing file:', file.name);
  return new Promise(resolve => setTimeout(resolve, 1000));
};

export const resetAllScores = async (): Promise<void> => {
  console.log('Resetting all scores');
  scores = []; // Clear the local mock store
  return Promise.resolve();
};