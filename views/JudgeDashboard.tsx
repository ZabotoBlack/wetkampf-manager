import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { Gymnast, Apparatus, Score, CompetitionMode } from '../types';
import { getGymnasts, submitScore } from '../services/dataService';
import { APPARATUS_FEMALE, APPARATUS_MALE, P_DEFAULTS } from '../constants';
import { validateApparatus, calculateFinalScore } from '../services/scoringLogic';
import { CheckCircle, AlertTriangle } from 'lucide-react';

export const JudgeDashboard: React.FC = () => {
  const [gymnasts, setGymnasts] = useState<Gymnast[]>([]);
  const [selectedApparatus, setSelectedApparatus] = useState<Apparatus | ''>('');
  const [selectedGymnastId, setSelectedGymnastId] = useState<string>('');
  const [mode, setMode] = useState<CompetitionMode>(CompetitionMode.P_STUFEN); // Could be set per competition
  
  // Scoring State
  const [dNote, setDNote] = useState<number>(0); // P-Stufen: Startwert
  const [deductions, setDeductions] = useState<number>(0); // Abzug
  const [lkD, setLkD] = useState<number>(0);
  const [lkE, setLkE] = useState<number>(0);
  const [lkNeutral, setLkNeutral] = useState<number>(0);

  const [message, setMessage] = useState<{type: 'success' | 'error', text: string} | null>(null);

  useEffect(() => {
    getGymnasts().then(setGymnasts);
  }, []);

  const handleApparatusChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setSelectedApparatus(e.target.value as Apparatus);
    setSelectedGymnastId('');
  };

  const availableGymnasts = gymnasts.filter(g => 
    selectedApparatus && validateApparatus(g.gender, selectedApparatus as Apparatus)
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedApparatus || !selectedGymnastId) return;

    let final = 0;
    let finalD = 0;
    let finalE = 0;
    let finalN = 0;

    if (mode === CompetitionMode.P_STUFEN) {
      final = calculateFinalScore('P_STUFEN', dNote, 0, deductions);
      finalD = dNote;
      finalN = deductions; // storing deductions in neutral for P-Stufen simplicity or just calc result
    } else {
      final = calculateFinalScore('LK', lkD, lkE, lkNeutral);
      finalD = lkD;
      finalE = lkE;
      finalN = lkNeutral;
    }

    const newScore: Score = {
      id: Math.random().toString(36).substr(2, 9),
      gymnastId: selectedGymnastId,
      apparatus: selectedApparatus as Apparatus,
      dNote: finalD,
      eNote: finalE,
      neutralDeductions: finalN,
      finalScore: Number(final.toFixed(3)),
      timestamp: Date.now()
    };

    await submitScore(newScore);
    setMessage({ type: 'success', text: 'Wertung gespeichert!' });
    
    // Reset form
    setDeductions(0);
    setLkD(0);
    setLkE(0);
    setLkNeutral(0);
    setTimeout(() => setMessage(null), 3000);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-bold text-gray-800">Kampfrichter Eingabe</h2>
        <select 
          value={mode} 
          onChange={(e) => setMode(e.target.value as CompetitionMode)}
          className="bg-white border border-gray-300 rounded px-3 py-1 text-sm"
        >
          <option value={CompetitionMode.P_STUFEN}>Modus: P-Stufen</option>
          <option value={CompetitionMode.LK}>Modus: LK (Kür)</option>
        </select>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card title="1. Gerät wählen" className="h-full">
          <label className="block text-sm font-medium text-gray-700 mb-2">Gerät / Apparatus</label>
          <select 
            className="w-full p-3 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
            value={selectedApparatus}
            onChange={handleApparatusChange}
          >
            <option value="">-- Wählen --</option>
            <optgroup label="Weiblich">
              {APPARATUS_FEMALE.map(a => <option key={a} value={a}>{a}</option>)}
            </optgroup>
            <optgroup label="Männlich">
              {APPARATUS_MALE.map(a => <option key={a} value={a}>{a}</option>)}
            </optgroup>
          </select>
        </Card>

        <Card title="2. Turner(in) wählen" className="h-full">
          <label className="block text-sm font-medium text-gray-700 mb-2">Name</label>
          <select 
            className="w-full p-3 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 disabled:bg-gray-100"
            value={selectedGymnastId}
            onChange={(e) => setSelectedGymnastId(e.target.value)}
            disabled={!selectedApparatus}
          >
            <option value="">-- Wählen --</option>
            {availableGymnasts.map(g => (
              <option key={g.id} value={g.id}>{g.name} ({g.club})</option>
            ))}
          </select>
          {selectedApparatus && availableGymnasts.length === 0 && (
            <p className="text-red-500 text-sm mt-2">Keine Turner für dieses Gerät verfügbar (Geschlecht beachten).</p>
          )}
        </Card>
      </div>

      {selectedGymnastId && (
        <Card title="3. Wertung eingeben" className="border-t-4 border-blue-600">
          <form onSubmit={handleSubmit} className="space-y-6">
            {mode === CompetitionMode.P_STUFEN ? (
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700">Ausgangswert (D-Note)</label>
                  <select 
                    className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                    value={dNote}
                    onChange={(e) => setDNote(Number(e.target.value))}
                  >
                    <option value="0">Wählen...</option>
                    {Object.entries(P_DEFAULTS).map(([key, val]) => (
                      <option key={key} value={val}>{key} ({val} Pkt)</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Abzug</label>
                  <input 
                    type="number" 
                    step="0.05"
                    className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                    value={deductions}
                    onChange={(e) => setDeductions(Number(e.target.value))}
                  />
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700">D-Note (Schwierigkeit)</label>
                  <input 
                    type="number" step="0.1"
                    className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                    value={lkD} onChange={(e) => setLkD(Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">E-Note (Ausführung)</label>
                  <input 
                    type="number" step="0.05" max="10"
                    className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                    value={lkE} onChange={(e) => setLkE(Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Neutrale Abzüge</label>
                  <input 
                    type="number" step="0.1"
                    className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                    value={lkNeutral} onChange={(e) => setLkNeutral(Number(e.target.value))}
                  />
                </div>
              </div>
            )}

            <div className="flex items-center justify-between pt-4 border-t border-gray-100">
              <div className="text-xl font-bold text-gray-800">
                Endwert: {mode === CompetitionMode.P_STUFEN 
                  ? Math.max(0, dNote - deductions).toFixed(2)
                  : Math.max(0, lkD + lkE - lkNeutral).toFixed(2)
                }
              </div>
              <button 
                type="submit" 
                className="bg-green-600 hover:bg-green-700 text-white font-bold py-3 px-8 rounded-lg shadow-md transition-transform transform hover:scale-105"
              >
                Speichern
              </button>
            </div>
          </form>
        </Card>
      )}

      {message && (
        <div className={`p-4 rounded-md flex items-center ${message.type === 'success' ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
          {message.type === 'success' ? <CheckCircle className="mr-2" /> : <AlertTriangle className="mr-2" />}
          {message.text}
        </div>
      )}
    </div>
  );
};