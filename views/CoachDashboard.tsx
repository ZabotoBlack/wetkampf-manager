import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { getTeams, getGymnasts, createTeam, createGymnast, getClubs, getCompetitions } from '../services/dataService';
import { Team, Gymnast, Gender, Club, CompetitionSummary } from '../types';
import { Plus, Users, Loader, Check, TriangleAlert } from 'lucide-react';

export const CoachDashboard: React.FC = () => {
  const [teams, setTeams] = useState<Team[]>([]);
  const [gymnasts, setGymnasts] = useState<Gymnast[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{type: 'success' | 'error', text: string} | null>(null);

  // New Team State
  const [newTeamName, setNewTeamName] = useState('');
  const [newTeamClub, setNewTeamClub] = useState('');
  const [newTeamCompetition, setNewTeamCompetition] = useState('');
  const [clubs, setClubs] = useState<Club[]>([]);
  const [competitions, setCompetitions] = useState<CompetitionSummary[]>([]);

  // New Gymnast State
  const [newGymnastName, setNewGymnastName] = useState('');
  const [newGymnastGender, setNewGymnastGender] = useState<Gender>(Gender.FEMALE);
  const [newGymnastTeamId, setNewGymnastTeamId] = useState('');
  const [newGymnastBirthYear, setNewGymnastBirthYear] = useState('');
  const [newGymnastLicense, setNewGymnastLicense] = useState('');
  const [newGymnastClass, setNewGymnastClass] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    const [t, g, c, comps] = await Promise.all([getTeams(), getGymnasts(), getClubs(), getCompetitions()]);
    setTeams(t);
    setGymnasts(g);
    setClubs(c);
    setCompetitions(comps);
  };

  const showStatus = (type: 'success' | 'error', text: string) => {
    setStatusMsg({ type, text });
    setTimeout(() => setStatusMsg(null), 5000);
  };

  const handleCreateTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTeamName || !newTeamClub || !newTeamCompetition) return;
    setIsLoading(true);
    try {
      await createTeam(newTeamName, Number(newTeamClub), Number(newTeamCompetition));
      await loadData();
      setNewTeamName('');
      setNewTeamClub('');
      setNewTeamCompetition('');
      showStatus('success', 'Mannschaft erfolgreich gemeldet.');
    } catch (err) {
      showStatus('error', 'Fehler beim Melden der Mannschaft.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddGymnast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newGymnastName || !newGymnastTeamId) return;
    setIsLoading(true);
    try {
      const team = teams.find(t => t.id === newGymnastTeamId);
      await createGymnast({
        name: newGymnastName,
        gender: newGymnastGender,
        teamId: newGymnastTeamId,
        club: team?.club || '',
        birthYear: newGymnastBirthYear ? parseInt(newGymnastBirthYear) : undefined,
        licenseNumber: newGymnastLicense || undefined,
        competitionClass: newGymnastClass || undefined
      });
      await loadData();
      setNewGymnastName('');
      setNewGymnastBirthYear('');
      setNewGymnastLicense('');
      setNewGymnastClass('');
      showStatus('success', 'Turner(in) erfolgreich gemeldet.');
    } catch (err) {
      showStatus('error', 'Fehler beim Melden.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {statusMsg && (
        <div className={`p-4 rounded-lg flex items-center shadow-sm animate-fade-in ${
          statusMsg.type === 'success' ? 'bg-green-100 text-green-800 border-l-4 border-green-500' : 'bg-red-100 text-red-800 border-l-4 border-red-500'
        }`}>
          {statusMsg.type === 'success' ? <Check className="w-5 h-5 mr-2" /> : <TriangleAlert className="w-5 h-5 mr-2" />}
          {statusMsg.text}
        </div>
      )}

      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-bold text-gray-800">Vereins-Meldeportal</h2>
        <span className="bg-blue-100 text-blue-800 text-sm font-medium px-3 py-1 rounded-full">Meldephase geöffnet</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="1. Mannschaft melden">
          <form onSubmit={handleCreateTeam} className="space-y-4">
            <div>
              <label htmlFor="team-club" className="block text-sm font-medium text-gray-700 mb-1">Verein</label>
              <select
                id="team-club"
                className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                value={newTeamClub}
                onChange={e => setNewTeamClub(e.target.value)}
              >
                <option value="">-- Verein wählen --</option>
                {clubs.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="team-competition" className="block text-sm font-medium text-gray-700 mb-1">Wettkampf</label>
              <select
                id="team-competition"
                className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                value={newTeamCompetition}
                onChange={e => setNewTeamCompetition(e.target.value)}
              >
                <option value="">-- Wettkampf wählen --</option>
                {competitions.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Mannschaftsname</label>
              <input 
                type="text" 
                className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                placeholder="z.B. TV Watzenborn 1"
                value={newTeamName}
                onChange={e => setNewTeamName(e.target.value)}
              />
            </div>
            <button 
              type="submit" 
              disabled={!newTeamName || !newTeamClub || !newTeamCompetition || isLoading}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded transition-colors flex justify-center items-center"
            >
              {isLoading ? <Loader className="animate-spin w-4 h-4 mr-2" /> : <Plus className="w-4 h-4 mr-2" />}
              Mannschaft melden
            </button>
          </form>
        </Card>

        <Card title="2. Turner/innen melden">
          <form onSubmit={handleAddGymnast} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
                <input 
                  type="text" 
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastName}
                  onChange={e => setNewGymnastName(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Geschlecht</label>
                <select
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastGender}
                  onChange={e => setNewGymnastGender(e.target.value as Gender)}
                >
                  <option value={Gender.FEMALE}>Weiblich</option>
                  <option value={Gender.MALE}>Männlich</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Jahrgang</label>
                <input 
                  type="number" 
                  placeholder="z.B. 2010"
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastBirthYear}
                  onChange={e => setNewGymnastBirthYear(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">DTB-ID (Startpass)</label>
                <input 
                  type="text" 
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastLicense}
                  onChange={e => setNewGymnastLicense(e.target.value)}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Wettkampfklasse</label>
                <input 
                  type="text" 
                  placeholder="z.B. LK 2"
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastClass}
                  onChange={e => setNewGymnastClass(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Mannschaft</label>
                <select
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 outline-none"
                  value={newGymnastTeamId}
                  onChange={e => setNewGymnastTeamId(e.target.value)}
                >
                  <option value="">-- Wählen --</option>
                  {teams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
            </div>
            <button 
              type="submit" 
              disabled={!newGymnastName || !newGymnastTeamId || isLoading}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded transition-colors flex justify-center items-center"
            >
              {isLoading ? <Loader className="animate-spin w-4 h-4 mr-2" /> : <Users className="w-4 h-4 mr-2" />}
              Turner(in) melden
            </button>
          </form>
        </Card>
      </div>

      <Card title="Gemeldete Mannschaften & Turner">
        <div className="space-y-6">
          {teams.length === 0 ? (
            <p className="text-gray-500 text-center py-4">Noch keine Mannschaften gemeldet.</p>
          ) : (
            teams.map(team => {
              const teamGymnasts = gymnasts.filter(g => g.teamId === team.id);
              return (
                <div key={team.id} className="border border-gray-200 rounded-lg overflow-hidden">
                  <div className="bg-gray-50 px-4 py-3 border-b border-gray-200 flex justify-between items-center">
                    <div>
                      <h3 className="font-bold text-gray-800">{team.name}</h3>
                      <p className="text-sm text-gray-500">{team.club}</p>
                    </div>
                    <span className="bg-white border border-gray-200 text-gray-600 text-xs px-2 py-1 rounded">
                      {teamGymnasts.length} Turner/innen
                    </span>
                  </div>
                  <div className="p-0">
                    {teamGymnasts.length === 0 ? (
                      <p className="text-sm text-gray-500 p-4">Keine Turner in dieser Mannschaft.</p>
                    ) : (
                      <table className="min-w-full divide-y divide-gray-200">
                        <thead className="bg-white">
                          <tr>
                            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Name</th>
                            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Jg.</th>
                            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Klasse</th>
                            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">DTB-ID</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                          {teamGymnasts.map(g => (
                            <tr key={g.id} className="hover:bg-gray-50">
                              <td className="px-4 py-2 text-sm font-medium text-gray-900">{g.name} ({g.gender})</td>
                              <td className="px-4 py-2 text-sm text-gray-500">{g.birthYear || '-'}</td>
                              <td className="px-4 py-2 text-sm text-gray-500">{g.competitionClass || '-'}</td>
                              <td className="px-4 py-2 text-sm text-gray-500 font-mono">{g.licenseNumber || '-'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </Card>
    </div>
  );
};
