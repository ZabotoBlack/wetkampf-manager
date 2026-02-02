import { Gymnast, Score, Team } from '../types';
import { MOCK_GYMNASTS, MOCK_SCORES, MOCK_TEAMS } from './mockData';

// In a real app, these would be fetch calls to the Python API
// For this environment, we use local state simulation

let scores: Score[] = [...MOCK_SCORES];
let teams: Team[] = [...MOCK_TEAMS];

export const getGymnasts = async (): Promise<Gymnast[]> => {
  return Promise.resolve(MOCK_GYMNASTS);
};

export const getTeams = async (): Promise<Team[]> => {
  return Promise.resolve(teams);
};

export const getScores = async (): Promise<Score[]> => {
  return Promise.resolve(scores);
};

export const submitScore = async (newScore: Score): Promise<void> => {
  scores = [...scores.filter(s => !(s.gymnastId === newScore.gymnastId && s.apparatus === newScore.apparatus)), newScore];
  return Promise.resolve();
};

export const getRankings = async (topN: number) => {
  // Logic to calculate rankings
  // 1. Group scores by gymnast
  const gymnastScores: Record<string, number> = {};
  scores.forEach(s => {
    if (!gymnastScores[s.gymnastId]) gymnastScores[s.gymnastId] = 0;
    gymnastScores[s.gymnastId] += s.finalScore;
  });

  // 2. Map to ranking objects
  const rankingList = MOCK_GYMNASTS.map(g => ({
    ...g,
    totalScore: gymnastScores[g.id] || 0
  })).sort((a, b) => b.totalScore - a.totalScore);

  return rankingList;
};

export const getTeamRankings = async (topN: number) => {
  // Team Ranking: Sum of Top N gymnasts (All-Around) per team
  
  // 1. Get All-Around for each gymnast
  const allAroundMap: Record<string, number> = {};
  scores.forEach(s => {
    if (!allAroundMap[s.gymnastId]) allAroundMap[s.gymnastId] = 0;
    allAroundMap[s.gymnastId] += s.finalScore;
  });

  // 2. Group by Team
  const teamResults = teams.map(team => {
    // Get all scores for team members
    const memberScores = team.gymnastIds
      .map(gid => allAroundMap[gid] || 0)
      .sort((a, b) => b - a); // Sort desc

    // Sum top N
    const topScores = memberScores.slice(0, topN);
    const totalTeamScore = topScores.reduce((sum, val) => sum + val, 0);

    return {
      ...team,
      totalScore: totalTeamScore
    };
  }).sort((a, b) => b.totalScore - a.totalScore);

  return teamResults;
};

// Admin Functions
export const createCompetition = async (name: string): Promise<void> => {
  console.log('Creating competition:', name);
  // Simulation: Just a delay
  return new Promise(resolve => setTimeout(resolve, 500));
};

export const createTeam = async (name: string, club: string): Promise<Team> => {
  const newTeam: Team = {
    id: Math.random().toString(36).substr(2, 9),
    name,
    club,
    gymnastIds: []
  };
  teams.push(newTeam);
  return Promise.resolve(newTeam);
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