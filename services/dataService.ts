import { Club, CompetitionSummary, Gymnast, Score, Team, Squad } from '../types';
import { api } from './apiClient';

async function jsonOrThrow(res: Response, msg: string) {
  if (!res.ok) {
    let detail = msg;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch { /* ignore */ }
    throw new Error(detail);
  }
  return res.json();
}

// ---------- Squads ----------

export const getSquads = async (): Promise<Squad[]> => {
  const data = await jsonOrThrow(await api('/api/squads/'), 'Failed to fetch squads');
  return data.map((s: any) => ({
    id: s.id.toString(),
    name: s.name,
    startingApparatus: s.starting_apparatus,
  }));
};

export const createSquad = async (
  name: string,
  startingApparatus: string,
  competitionId: number,
): Promise<Squad> => {
  const data = await jsonOrThrow(
    await api('/api/squads/', {
      method: 'POST',
      body: JSON.stringify({
        name,
        starting_apparatus: startingApparatus,
        competition: competitionId,
      }),
    }),
    'Failed to create squad',
  );
  return {
    id: data.id.toString(),
    name: data.name,
    startingApparatus: data.starting_apparatus,
  };
};

export const assignGymnastToSquad = async (
  gymnastId: string,
  squadId: string,
): Promise<void> => {
  await jsonOrThrow(
    await api(`/api/gymnasts/${gymnastId}/`, {
      method: 'PATCH',
      body: JSON.stringify({ squad: parseInt(squadId, 10) }),
    }),
    'Failed to assign gymnast to squad',
  );
};

// ---------- Gymnasts / Teams / Scores ----------

export const getGymnasts = async (): Promise<Gymnast[]> => {
  const data = await jsonOrThrow(await api('/api/gymnasts/'), 'Failed to fetch gymnasts');
  return data.map((g: any) => ({
    id: g.id.toString(),
    name: g.name,
    gender: g.gender,
    teamId: g.team.toString(),
    club: '',
    birthYear: g.birth_year ?? undefined,
    licenseNumber: g.license_number ?? undefined,
    competitionClass: g.competition_class ?? undefined,
    squadId: g.squad ? g.squad.toString() : undefined,
  }));
};

export const getTeams = async (): Promise<Team[]> => {
  const data = await jsonOrThrow(await api('/api/teams/'), 'Failed to fetch teams');
  return data.map((t: any) => ({
    id: t.id.toString(),
    name: t.name,
    club: t.club.toString(),
    gymnastIds: [],
  }));
};

export const getScores = async (): Promise<Score[]> => {
  const data = await jsonOrThrow(await api('/api/scores/'), 'Failed to fetch scores');
  return data.map((s: any) => ({
    id: s.id.toString(),
    gymnastId: s.gymnast.toString(),
    apparatus: s.apparatus,
    dNote: Number(s.d_note),
    eNote: Number(s.e_note),
    neutralDeductions: Number(s.neutral_deductions),
    finalScore: Number(s.final_score),
    timestamp: s.timestamp ? Date.parse(s.timestamp) : Date.now(),
  }));
};

export const submitScore = async (newScore: Score): Promise<void> => {
  await jsonOrThrow(
    await api('/api/scores/', {
      method: 'POST',
      body: JSON.stringify({
        gymnast: parseInt(newScore.gymnastId, 10),
        apparatus: newScore.apparatus,
        d_note: newScore.dNote,
        e_note: newScore.eNote,
        neutral_deductions: newScore.neutralDeductions,
      }),
    }),
    'Failed to submit score',
  );
};

// ---------- Rankings ----------

export const getRankings = async (_topN: number) => {
  const data = await jsonOrThrow(
    await api('/api/rankings/individual'),
    'Failed to fetch individual rankings',
  );
  return data.map((r: any) => ({
    id: r.id.toString(),
    name: r.name,
    gender: r.gender,
    teamId: r.team_id?.toString(),
    club: '',
    totalScore: r.total_score,
  }));
};

export const getTeamRankings = async (topN: number) => {
  const data = await jsonOrThrow(
    await api(`/api/rankings/team?top_n=${topN}`),
    'Failed to fetch team rankings',
  );
  return data.map((t: any) => ({
    id: t.id.toString(),
    name: t.name,
    club: t.club_id?.toString() ?? '',
    gymnastIds: [],
    totalScore: t.total_score,
  }));
};

// ---------- Admin ----------

export const getClubs = async (): Promise<Club[]> => {
  const data = await jsonOrThrow(await api('/api/clubs/'), 'Failed to fetch clubs');
  return data.map((c: any) => ({ id: c.id.toString(), name: c.name }));
};

export const getCompetitions = async (): Promise<CompetitionSummary[]> => {
  const data = await jsonOrThrow(await api('/api/competitions/'), 'Failed to fetch competitions');
  return data.map((c: any) => ({ id: c.id.toString(), name: c.name }));
};

export const createCompetition = async (name: string): Promise<void> => {
  await jsonOrThrow(
    await api('/api/competitions/', {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),
    'Failed to create competition',
  );
};

export const createTeam = async (
  name: string,
  clubId: number,
  competitionId: number,
): Promise<Team> => {
  const data = await jsonOrThrow(
    await api('/api/teams/', {
      method: 'POST',
      body: JSON.stringify({ name, club: clubId, competition: competitionId }),
    }),
    'Failed to create team',
  );
  return {
    id: data.id.toString(),
    name: data.name,
    club: data.club.toString(),
    gymnastIds: [],
  };
};

export const createGymnast = async (gymnast: Omit<Gymnast, 'id'>): Promise<Gymnast> => {
  const data = await jsonOrThrow(
    await api('/api/gymnasts/', {
      method: 'POST',
      body: JSON.stringify({
        name: gymnast.name,
        gender: gymnast.gender,
        team: parseInt(gymnast.teamId, 10),
        birth_year: gymnast.birthYear ?? null,
        license_number: gymnast.licenseNumber ?? null,
        competition_class: gymnast.competitionClass ?? null,
      }),
    }),
    'Failed to create gymnast',
  );
  return {
    id: data.id.toString(),
    name: data.name,
    gender: data.gender,
    teamId: data.team.toString(),
    club: gymnast.club,
    birthYear: data.birth_year ?? undefined,
    licenseNumber: data.license_number ?? undefined,
    competitionClass: data.competition_class ?? undefined,
  };
};

export const importData = async (_file: File): Promise<void> => {
  // Roster import is handled in /admin/ via django-import-export.
  throw new Error('Bulk import is available via the Django admin UI (django-import-export).');
};

export const resetAllScores = async (): Promise<void> => {
  const scores = await jsonOrThrow(await api('/api/scores/'), 'Failed to list scores');
  await Promise.all(
    scores.map((s: any) =>
      api(`/api/scores/${s.id}/`, { method: 'DELETE' }),
    ),
  );
};
