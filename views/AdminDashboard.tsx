import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { createCompetition, importData, resetAllScores, getTeams, createTeam, getGymnasts, createGymnast, getSquads, createSquad, assignGymnastToSquad, getClubs, getCompetitions } from '../services/dataService';
import { TriangleAlert, Upload, Plus, Trash2, Settings, X, Check, Loader, Users, LayoutList } from 'lucide-react';
import { Team, Gymnast, Gender, Squad, Club, CompetitionSummary } from '../types';
import { APPARATUS_FEMALE, APPARATUS_MALE } from '../constants';

export const AdminDashboard: React.FC = () => {
  const [activeModal, setActiveModal] = useState<'newComp' | 'import' | 'reset' | 'config' | null>(null);
  
  // State for modals
  const [newCompName, setNewCompName] = useState('');
  const [importFile, setImportFile] = useState<File | null>(null);
  const [statusMsg, setStatusMsg] = useState<{type: 'success' | 'error', text: string} | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  // Config Modal State
  const [configTab, setConfigTab] = useState<'teams' | 'apparatus' | 'gymnasts' | 'squads'>('teams');
  const [teamList, setTeamList] = useState<Team[]>([]);
  const [newTeamName, setNewTeamName] = useState('');
  const [newTeamClub, setNewTeamClub] = useState('');
  const [newTeamCompetition, setNewTeamCompetition] = useState('');
  const [clubList, setClubList] = useState<Club[]>([]);
  const [competitionList, setCompetitionList] = useState<CompetitionSummary[]>([]);

  const [gymnastList, setGymnastList] = useState<Gymnast[]>([]);
  const [newGymnastName, setNewGymnastName] = useState('');
  const [newGymnastGender, setNewGymnastGender] = useState<Gender>(Gender.FEMALE);
  const [newGymnastTeamId, setNewGymnastTeamId] = useState('');
  const [newGymnastBirthYear, setNewGymnastBirthYear] = useState('');
  const [newGymnastLicense, setNewGymnastLicense] = useState('');
  const [newGymnastClass, setNewGymnastClass] = useState('');

  const [squadList, setSquadList] = useState<Squad[]>([]);
  const [newSquadName, setNewSquadName] = useState('');
  const [newSquadApparatus, setNewSquadApparatus] = useState('');
  const [newSquadCompetition, setNewSquadCompetition] = useState('');

  // Load data when config modal opens
  useEffect(() => {
    if (activeModal === 'config') {
      Promise.all([getTeams(), getGymnasts(), getSquads(), getClubs(), getCompetitions()])
        .then(([teams, gymnasts, squads, clubs, competitions]) => {
          setTeamList(teams);
          setGymnastList(gymnasts);
          setSquadList(squads);
          setClubList(clubs);
          setCompetitionList(competitions);
        })
        .catch(() => showStatus('error', 'Daten konnten nicht geladen werden.'));
    }
  }, [activeModal]);

  const showStatus = (type: 'success' | 'error', text: string) => {
    setStatusMsg({ type, text });
    setTimeout(() => setStatusMsg(null), 5000);
  };

  const handleCreateCompetition = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCompName) return;
    setIsLoading(true);
    try {
      await createCompetition(newCompName);
      showStatus('success', `Wettkampf "${newCompName}" erfolgreich erstellt.`);
      setNewCompName('');
      setActiveModal(null);
    } catch (err) {
      showStatus('error', 'Fehler beim Erstellen.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;
    setIsLoading(true);
    try {
      await importData(importFile);
      showStatus('success', `Daten aus "${importFile.name}" wurden importiert.`);
      setImportFile(null);
      setActiveModal(null);
    } catch (err) {
      showStatus('error', 'Import fehlgeschlagen.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = async () => {
    setIsLoading(true);
    try {
      await resetAllScores();
      showStatus('success', 'Alle Wertungen wurden erfolgreich zurückgesetzt.');
      setActiveModal(null);
    } catch (err) {
      showStatus('error', 'Fehler beim Zurücksetzen.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTeamName || !newTeamClub || !newTeamCompetition) return;
    setIsLoading(true);
    try {
      await createTeam(newTeamName, Number(newTeamClub), Number(newTeamCompetition));
      const updatedTeams = await getTeams();
      setTeamList(updatedTeams);
      setNewTeamName('');
      setNewTeamClub('');
      setNewTeamCompetition('');
      showStatus('success', 'Mannschaft hinzugefügt.');
    } catch (err) {
      showStatus('error', 'Fehler beim Hinzufügen.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddGymnast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newGymnastName || !newGymnastTeamId) return;
    setIsLoading(true);
    try {
      const team = teamList.find(t => t.id === newGymnastTeamId);
      await createGymnast({
        name: newGymnastName,
        gender: newGymnastGender,
        teamId: newGymnastTeamId,
        club: team?.club || '',
        birthYear: newGymnastBirthYear ? parseInt(newGymnastBirthYear) : undefined,
        licenseNumber: newGymnastLicense || undefined,
        competitionClass: newGymnastClass || undefined
      });
      const updatedGymnasts = await getGymnasts();
      setGymnastList(updatedGymnasts);
      setNewGymnastName('');
      setNewGymnastBirthYear('');
      setNewGymnastLicense('');
      setNewGymnastClass('');
      showStatus('success', 'Turner(in) hinzugefügt.');
    } catch (err) {
      showStatus('error', 'Fehler beim Hinzufügen.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddSquad = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSquadName || !newSquadApparatus || !newSquadCompetition) return;
    setIsLoading(true);
    try {
      await createSquad(newSquadName, newSquadApparatus, Number(newSquadCompetition));
      const updatedSquads = await getSquads();
      setSquadList(updatedSquads);
      setNewSquadName('');
      setNewSquadApparatus('');
      setNewSquadCompetition('');
      showStatus('success', 'Riege hinzugefügt.');
    } catch (err) {
      showStatus('error', 'Fehler beim Hinzufügen der Riege.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAssignGymnast = async (gymnastId: string, squadId: string) => {
    setIsLoading(true);
    try {
      await assignGymnastToSquad(gymnastId, squadId);
      const updatedGymnasts = await getGymnasts();
      setGymnastList(updatedGymnasts);
      showStatus('success', 'Turner(in) der Riege zugewiesen.');
    } catch (err) {
      showStatus('error', 'Fehler bei der Zuweisung.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto">
      {/* Status Toast */}
      {statusMsg && (
        <div className={`mb-6 p-4 rounded-lg flex items-center shadow-sm animate-fade-in ${
          statusMsg.type === 'success' ? 'bg-green-100 text-green-800 border-l-4 border-green-500' : 'bg-red-100 text-red-800 border-l-4 border-red-500'
        }`}>
          {statusMsg.type === 'success' ? <Check className="w-5 h-5 mr-2" /> : <TriangleAlert className="w-5 h-5 mr-2" />}
          {statusMsg.text}
        </div>
      )}

      <Card title="Wettkampfleitung" className="mb-6">
        <p className="text-gray-600 mb-6">
          Verwaltung der laufenden Wettkämpfe, Turner-Daten und Systemeinstellungen.
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <button 
            onClick={() => setActiveModal('newComp')}
            className="p-5 bg-white border border-gray-200 rounded-xl hover:bg-blue-50 hover:border-blue-300 transition-all text-left flex items-center space-x-4 shadow-sm group"
          >
            <div className="bg-blue-100 p-3 rounded-full text-blue-600 group-hover:bg-blue-600 group-hover:text-white transition-colors">
               <Plus size={24} />
            </div>
            <div>
              <span className="block font-bold text-gray-800">Neuer Wettkampf</span>
              <span className="text-xs text-gray-500">Name & Datum anlegen</span>
            </div>
          </button>
          
          <button 
            onClick={() => setActiveModal('import')}
            className="p-5 bg-white border border-gray-200 rounded-xl hover:bg-blue-50 hover:border-blue-300 transition-all text-left flex items-center space-x-4 shadow-sm group"
          >
            <div className="bg-indigo-100 p-3 rounded-full text-indigo-600 group-hover:bg-indigo-600 group-hover:text-white transition-colors">
               <Upload size={24} />
            </div>
             <div>
              <span className="block font-bold text-gray-800">Daten Import</span>
              <span className="text-xs text-gray-500">CSV (Turner/Riegen)</span>
            </div>
          </button>

          <button 
            onClick={() => setActiveModal('config')}
            className="p-5 bg-white border border-gray-200 rounded-xl hover:bg-blue-50 hover:border-blue-300 transition-all text-left flex items-center space-x-4 shadow-sm group"
          >
            <div className="bg-orange-100 p-3 rounded-full text-orange-600 group-hover:bg-orange-600 group-hover:text-white transition-colors">
               <Settings size={24} />
            </div>
             <div>
              <span className="block font-bold text-gray-800">Konfiguration</span>
              <span className="text-xs text-gray-500">Geräte & Riegen</span>
            </div>
          </button>

          <button 
            onClick={() => setActiveModal('reset')}
            className="p-5 bg-white border border-red-200 rounded-xl hover:bg-red-50 hover:border-red-300 transition-all text-left flex items-center space-x-4 shadow-sm group"
          >
            <div className="bg-red-100 p-3 rounded-full text-red-600 group-hover:bg-red-600 group-hover:text-white transition-colors">
               <Trash2 size={24} />
            </div>
             <div>
              <span className="block font-bold text-gray-800">Reset</span>
              <span className="text-xs text-gray-500">Alle Wertungen löschen</span>
            </div>
          </button>
        </div>
      </Card>

      {/* Modals Overlay */}
      {activeModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl shadow-2xl max-w-lg w-full p-6 relative animate-fade-in-up max-h-[90vh] overflow-y-auto">
            <button 
              onClick={() => !isLoading && setActiveModal(null)}
              className="absolute top-4 right-4 text-gray-400 hover:text-gray-600"
              disabled={isLoading}
            >
              <X size={20} />
            </button>

            {/* NEW COMPETITION MODAL */}
            {activeModal === 'newComp' && (
              <form onSubmit={handleCreateCompetition}>
                <h3 className="text-xl font-bold mb-4 text-gray-800">Neuen Wettkampf anlegen</h3>
                <div className="mb-6">
                  <label className="block text-sm font-medium text-gray-700 mb-2">Name des Wettkampfs</label>
                  <input 
                    type="text" 
                    className="w-full border border-gray-300 rounded-lg p-3 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
                    placeholder="z.B. Gau-Kinderturnfest 2024"
                    value={newCompName}
                    onChange={e => setNewCompName(e.target.value)}
                    required
                    disabled={isLoading}
                  />
                </div>
                <div className="flex justify-end space-x-3">
                  <button 
                    type="button" 
                    onClick={() => setActiveModal(null)} 
                    className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg font-medium"
                    disabled={isLoading}
                  >
                    Abbrechen
                  </button>
                  <button 
                    type="submit" 
                    className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 font-bold flex items-center"
                    disabled={isLoading}
                  >
                    {isLoading && <Loader className="animate-spin w-4 h-4 mr-2" />}
                    Erstellen
                  </button>
                </div>
              </form>
            )}

            {/* CONFIGURATION MODAL */}
            {activeModal === 'config' && (
              <div className="flex flex-col h-full">
                <h3 className="text-xl font-bold mb-4 text-gray-800 flex items-center">
                  <Settings className="w-6 h-6 mr-2 text-orange-600" />
                  Konfiguration
                </h3>
                
                {/* Tabs */}
                <div className="flex space-x-2 border-b border-gray-200 mb-4">
                  <button
                    onClick={() => setConfigTab('teams')}
                    className={`px-4 py-2 font-medium text-sm rounded-t-lg transition-colors ${
                      configTab === 'teams' 
                        ? 'bg-blue-50 text-blue-700 border-b-2 border-blue-600' 
                        : 'text-gray-500 hover:text-gray-700'
                    }`}
                  >
                    Mannschaften & Riegen
                  </button>
                  <button
                     onClick={() => setConfigTab('apparatus')}
                     className={`px-4 py-2 font-medium text-sm rounded-t-lg transition-colors ${
                       configTab === 'apparatus' 
                         ? 'bg-blue-50 text-blue-700 border-b-2 border-blue-600' 
                         : 'text-gray-500 hover:text-gray-700'
                     }`}
                  >
                    Geräte
                  </button>
                  <button
                     onClick={() => setConfigTab('gymnasts')}
                     className={`px-4 py-2 font-medium text-sm rounded-t-lg transition-colors ${
                       configTab === 'gymnasts' 
                         ? 'bg-blue-50 text-blue-700 border-b-2 border-blue-600' 
                         : 'text-gray-500 hover:text-gray-700'
                     }`}
                  >
                    Turner/innen
                  </button>
                  <button
                     onClick={() => setConfigTab('squads')}
                     className={`px-4 py-2 font-medium text-sm rounded-t-lg transition-colors ${
                       configTab === 'squads' 
                         ? 'bg-blue-50 text-blue-700 border-b-2 border-blue-600' 
                         : 'text-gray-500 hover:text-gray-700'
                     }`}
                  >
                    Riegen
                  </button>
                </div>

                {configTab === 'teams' ? (
                  <div>
                    <div className="bg-gray-50 p-4 rounded-lg mb-6 border border-gray-100">
                      <h4 className="font-semibold text-gray-700 mb-3 text-sm">Neue Mannschaft anlegen</h4>
                      <form onSubmit={handleAddTeam} className="space-y-3">
                        <input 
                          type="text" 
                          placeholder="Name der Mannschaft (z.B. TV Watzenborn 1)"
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newTeamName}
                          onChange={(e) => setNewTeamName(e.target.value)}
                        />
                        <select
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newTeamClub}
                          onChange={(e) => setNewTeamClub(e.target.value)}
                        >
                          <option value="">-- Verein wählen --</option>
                          {clubList.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                        </select>
                        <select
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newTeamCompetition}
                          onChange={(e) => setNewTeamCompetition(e.target.value)}
                        >
                          <option value="">-- Wettkampf wählen --</option>
                          {competitionList.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                        </select>
                        <button 
                          type="submit" 
                          disabled={!newTeamName || !newTeamClub || !newTeamCompetition || isLoading}
                          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded text-sm transition-colors flex justify-center items-center"
                        >
                          {isLoading ? <Loader className="animate-spin w-4 h-4" /> : 'Hinzufügen'}
                        </button>
                      </form>
                    </div>

                    <h4 className="font-semibold text-gray-700 mb-2 text-sm">Aktuelle Mannschaften</h4>
                    <div className="max-h-60 overflow-y-auto border border-gray-200 rounded-lg">
                      {teamList.length === 0 ? (
                        <p className="p-4 text-center text-gray-400 text-sm">Keine Mannschaften vorhanden.</p>
                      ) : (
                        <ul className="divide-y divide-gray-100">
                          {teamList.map(team => (
                            <li key={team.id} className="p-3 flex justify-between items-center hover:bg-gray-50">
                              <div>
                                <div className="font-medium text-gray-800">{team.name}</div>
                                <div className="text-xs text-gray-500">{team.club} • {team.gymnastIds.length} Turner</div>
                              </div>
                              <div className="bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded">
                                ID: {team.id}
                              </div>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                ) : configTab === 'gymnasts' ? (
                  <div>
                    <div className="bg-gray-50 p-4 rounded-lg mb-6 border border-gray-100">
                      <h4 className="font-semibold text-gray-700 mb-3 text-sm">Neue(n) Turner(in) anlegen</h4>
                      <form onSubmit={handleAddGymnast} className="space-y-3">
                        <div className="grid grid-cols-2 gap-3">
                          <input 
                            type="text" 
                            placeholder="Name"
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastName}
                            onChange={(e) => setNewGymnastName(e.target.value)}
                          />
                          <select
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastGender}
                            onChange={(e) => setNewGymnastGender(e.target.value as Gender)}
                          >
                            <option value={Gender.FEMALE}>Weiblich</option>
                            <option value={Gender.MALE}>Männlich</option>
                          </select>
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                          <input 
                            type="number" 
                            placeholder="Jahrgang (z.B. 2010)"
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastBirthYear}
                            onChange={(e) => setNewGymnastBirthYear(e.target.value)}
                          />
                          <input 
                            type="text" 
                            placeholder="Startpass-Nr. (DTB-ID)"
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastLicense}
                            onChange={(e) => setNewGymnastLicense(e.target.value)}
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                          <input 
                            type="text" 
                            placeholder="Wettkampfklasse (z.B. LK 2)"
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastClass}
                            onChange={(e) => setNewGymnastClass(e.target.value)}
                          />
                          <select
                            className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                            value={newGymnastTeamId}
                            onChange={(e) => setNewGymnastTeamId(e.target.value)}
                          >
                            <option value="">-- Mannschaft wählen --</option>
                            {teamList.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                          </select>
                        </div>
                        <button 
                          type="submit" 
                          disabled={!newGymnastName || !newGymnastTeamId || isLoading}
                          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded text-sm transition-colors flex justify-center items-center"
                        >
                          {isLoading ? <Loader className="animate-spin w-4 h-4" /> : 'Hinzufügen'}
                        </button>
                      </form>
                    </div>

                    <h4 className="font-semibold text-gray-700 mb-2 text-sm">Aktuelle Turner/innen</h4>
                    <div className="max-h-60 overflow-y-auto border border-gray-200 rounded-lg">
                      {gymnastList.length === 0 ? (
                        <p className="p-4 text-center text-gray-400 text-sm">Keine Turner vorhanden.</p>
                      ) : (
                        <ul className="divide-y divide-gray-100">
                          {gymnastList.map(g => (
                            <li key={g.id} className="p-3 flex justify-between items-center hover:bg-gray-50">
                              <div>
                                <div className="font-medium text-gray-800">{g.name} <span className="text-gray-400 text-xs">({g.gender})</span></div>
                                <div className="text-xs text-gray-500">
                                  {g.club} • Jg: {g.birthYear || '-'} • Klasse: {g.competitionClass || '-'} • ID: {g.licenseNumber || '-'}
                                </div>
                              </div>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                ) : configTab === 'squads' ? (
                  <div>
                    <div className="bg-gray-50 p-4 rounded-lg mb-6 border border-gray-100">
                      <h4 className="font-semibold text-gray-700 mb-3 text-sm">Neue Riege anlegen</h4>
                      <form onSubmit={handleAddSquad} className="space-y-3">
                        <input 
                          type="text" 
                          placeholder="Name der Riege (z.B. Riege 1)"
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newSquadName}
                          onChange={(e) => setNewSquadName(e.target.value)}
                        />
                        <select
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newSquadApparatus}
                          onChange={(e) => setNewSquadApparatus(e.target.value)}
                        >
                          <option value="">-- Startgerät wählen --</option>
                          <optgroup label="Weiblich">
                            {APPARATUS_FEMALE.map(a => <option key={a} value={a}>{a}</option>)}
                          </optgroup>
                          <optgroup label="Männlich">
                            {APPARATUS_MALE.map(a => <option key={a} value={a}>{a}</option>)}
                          </optgroup>
                        </select>
                        <select
                          className="w-full p-2 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                          value={newSquadCompetition}
                          onChange={(e) => setNewSquadCompetition(e.target.value)}
                        >
                          <option value="">-- Wettkampf wählen --</option>
                          {competitionList.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                        </select>
                        <button 
                          type="submit" 
                          disabled={!newSquadName || !newSquadApparatus || !newSquadCompetition || isLoading}
                          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded text-sm transition-colors flex justify-center items-center"
                        >
                          {isLoading ? <Loader className="animate-spin w-4 h-4" /> : 'Hinzufügen'}
                        </button>
                      </form>
                    </div>

                    <h4 className="font-semibold text-gray-700 mb-2 text-sm">Riegeneinteilung</h4>
                    <div className="max-h-60 overflow-y-auto border border-gray-200 rounded-lg">
                      {gymnastList.length === 0 ? (
                        <p className="p-4 text-center text-gray-400 text-sm">Keine Turner vorhanden.</p>
                      ) : (
                        <ul className="divide-y divide-gray-100">
                          {gymnastList.map(g => (
                            <li key={g.id} className="p-3 flex justify-between items-center hover:bg-gray-50">
                              <div>
                                <div className="font-medium text-gray-800">{g.name}</div>
                                <div className="text-xs text-gray-500">{g.club}</div>
                              </div>
                              <select
                                className="p-1 border border-gray-300 rounded text-xs focus:ring-2 focus:ring-blue-500 outline-none"
                                value={g.squadId || ''}
                                onChange={(e) => handleAssignGymnast(g.id, e.target.value)}
                                disabled={isLoading}
                              >
                                <option value="">-- Keine Riege --</option>
                                {squadList.map(s => <option key={s.id} value={s.id}>{s.name} ({s.startingApparatus})</option>)}
                              </select>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                ) : (
                  <div>
                    <p className="text-sm text-gray-600 mb-4 bg-yellow-50 p-3 rounded border border-yellow-200">
                      Die Geräte sind gemäß DTB-Standards für P-Stufen und LK vorinstalliert.
                    </p>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <h5 className="font-bold text-gray-800 mb-2 text-sm border-b pb-1">Weiblich</h5>
                        <ul className="space-y-1">
                          {APPARATUS_FEMALE.map(a => (
                            <li key={a} className="text-sm text-gray-600 flex items-center">
                              <Check className="w-3 h-3 mr-2 text-green-500" /> {a}
                            </li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <h5 className="font-bold text-gray-800 mb-2 text-sm border-b pb-1">Männlich</h5>
                         <ul className="space-y-1">
                          {APPARATUS_MALE.map(a => (
                            <li key={a} className="text-sm text-gray-600 flex items-center">
                              <Check className="w-3 h-3 mr-2 text-green-500" /> {a}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* IMPORT MODAL */}
            {activeModal === 'import' && (
              <form onSubmit={handleImport}>
                <h3 className="text-xl font-bold mb-2 text-gray-800">Daten Importieren</h3>
                <p className="text-sm text-gray-500 mb-6">Laden Sie eine CSV-Datei mit Turnerdaten oder Riegenlisten hoch.</p>
                
                <div className="mb-6">
                   <label className={`flex flex-col items-center justify-center w-full h-32 border-2 border-dashed rounded-lg cursor-pointer transition-colors ${importFile ? 'border-indigo-500 bg-indigo-50' : 'border-gray-300 hover:bg-gray-50'}`}>
                        <div className="flex flex-col items-center justify-center pt-5 pb-6">
                            {importFile ? (
                              <>
                                <Check className="w-8 h-8 text-indigo-500 mb-2" />
                                <p className="text-sm text-indigo-600 font-semibold">{importFile.name}</p>
                              </>
                            ) : (
                              <>
                                <Upload className="w-8 h-8 text-gray-400 mb-2" />
                                <p className="text-sm text-gray-500"><span className="font-semibold">Klicken zum Auswählen</span></p>
                                <p className="text-xs text-gray-500">CSV Datei</p>
                              </>
                            )}
                        </div>
                        <input 
                          type="file" 
                          className="hidden" 
                          accept=".csv"
                          onChange={e => setImportFile(e.target.files?.[0] || null)}
                          disabled={isLoading}
                        />
                    </label>
                </div>

                <div className="flex justify-end space-x-3">
                  <button 
                    type="button" 
                    onClick={() => setActiveModal(null)} 
                    className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg font-medium"
                    disabled={isLoading}
                  >
                    Abbrechen
                  </button>
                  <button 
                    type="submit" 
                    disabled={!importFile || isLoading} 
                    className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 font-bold disabled:opacity-50 flex items-center"
                  >
                     {isLoading && <Loader className="animate-spin w-4 h-4 mr-2" />}
                    Importieren
                  </button>
                </div>
              </form>
            )}

            {/* RESET SCORES MODAL */}
            {activeModal === 'reset' && (
              <div>
                <div className="flex items-center text-red-600 mb-4 bg-red-50 p-3 rounded-lg w-fit">
                  <TriangleAlert size={24} className="mr-2" />
                  <h3 className="text-lg font-bold">Warnung</h3>
                </div>
                <h4 className="text-lg font-bold text-gray-900 mb-2">Alle Wertungen löschen?</h4>
                <p className="text-gray-600 mb-8 leading-relaxed">
                  Sind Sie sicher, dass Sie alle Wertungen für den aktuellen Wettkampf unwiderruflich löschen möchten? 
                  <br/><span className="text-xs font-bold uppercase text-red-500 mt-2 block">Dies kann nicht rückgängig gemacht werden.</span>
                </p>
                <div className="flex justify-end space-x-3">
                  <button 
                    onClick={() => setActiveModal(null)} 
                    className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg font-medium"
                    disabled={isLoading}
                  >
                    Abbrechen
                  </button>
                  <button 
                    onClick={handleReset} 
                    className="px-6 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 font-bold flex items-center"
                    disabled={isLoading}
                  >
                     {isLoading && <Loader className="animate-spin w-4 h-4 mr-2" />}
                    Ja, alles löschen
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};