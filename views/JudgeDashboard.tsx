import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { Gymnast, Apparatus, Score, CompetitionMode } from '../types';
import { getGymnasts, submitScore } from '../services/dataService';
import { APPARATUS_FEMALE, APPARATUS_MALE, P_DEFAULTS } from '../constants';
import { validateApparatus, calculateFinalScore, calculateAverageENote } from '../services/scoringLogic';
import { CircleCheck, TriangleAlert, Plus, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const JudgeDashboard: React.FC = () => {
  const { hasPermission } = useAuth();
  const [gymnasts, setGymnasts] = useState<Gymnast[]>([]);
  const [selectedApparatus, setSelectedApparatus] = useState<Apparatus | ''>('');
  const [selectedGymnastId, setSelectedGymnastId] = useState<string>('');
  const [mode, setMode] = useState<CompetitionMode>(CompetitionMode.P_STUFEN); // Could be set per competition
  
  // Scoring State
  const [dNote, setDNote] = useState<number>(0); // P-Stufen: Startwert
  const [pDeductions, setPDeductions] = useState<number[]>([0]); // Abzug
  const [lkD, setLkD] = useState<number>(0);
  const [lkENotes, setLkENotes] = useState<number[]>([0]);
  const [lkNeutral, setLkNeutral] = useState<number>(0);

  // D-Note Calculator State (LK)
  const [showDCalculator, setShowDCalculator] = useState(false);
  const [lkEg, setLkEg] = useState<number>(0); // Element Groups (max 2.0)
  const [lkElements, setLkElements] = useState<number>(0); // Top 8 elements sum
  const [lkCv, setLkCv] = useState<number>(0); // Connection Value

  // Update lkD when calculator values change
  useEffect(() => {
    if (showDCalculator) {
      setLkD(Number((lkEg + lkElements + lkCv).toFixed(2)));
    }
  }, [lkEg, lkElements, lkCv, showDCalculator]);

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

  const canSubmitScore = selectedApparatus ? hasPermission('submit:score', selectedApparatus) : false;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedApparatus || !selectedGymnastId) return;
    
    if (!canSubmitScore) {
      setMessage({ type: 'error', text: 'Sie haben keine Berechtigung, Wertungen für dieses Gerät einzugeben.' });
      return;
    }

    let final = 0;
    let finalD = 0;
    let finalE = 0;
    let finalN = 0;

    if (mode === CompetitionMode.P_STUFEN) {
      const avgDeduction = calculateAverageENote(pDeductions);
      final = calculateFinalScore('P_STUFEN', dNote, 0, avgDeduction);
      finalD = dNote;
      finalN = avgDeduction; // storing deductions in neutral for P-Stufen simplicity or just calc result
    } else {
      const avgE = calculateAverageENote(lkENotes);
      final = calculateFinalScore('LK', lkD, avgE, lkNeutral);
      finalD = lkD;
      finalE = avgE;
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

    try {
      await submitScore(newScore);
      setMessage({ type: 'success', text: 'Wertung gespeichert!' });
      
      // Reset form
      setPDeductions([0]);
      setLkD(0);
      setLkENotes([0]);
      setLkNeutral(0);
      setLkEg(0);
      setLkElements(0);
      setLkCv(0);
      setShowDCalculator(false);
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message || 'Fehler beim Speichern der Wertung.' });
    }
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
          {selectedApparatus && !canSubmitScore && (
            <p className="text-red-500 text-sm mt-2 flex items-center">
              <TriangleAlert className="w-4 h-4 mr-1" /> Keine Berechtigung für dieses Gerät.
            </p>
          )}
        </Card>

        <Card title="2. Turner(in) wählen" className="h-full">
          <label className="block text-sm font-medium text-gray-700 mb-2">Name</label>
          <select 
            className="w-full p-3 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 disabled:bg-gray-100"
            value={selectedGymnastId}
            onChange={(e) => setSelectedGymnastId(e.target.value)}
            disabled={!selectedApparatus || !canSubmitScore}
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
              <div className="space-y-4">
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
                </div>
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <label className="block text-sm font-medium text-gray-700">Abzüge (Kampfrichter)</label>
                    <button 
                      type="button" 
                      onClick={() => setPDeductions([...pDeductions, 0])}
                      className="text-sm text-blue-600 hover:text-blue-800 flex items-center"
                    >
                      <Plus className="w-4 h-4 mr-1" /> KR hinzufügen
                    </button>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {pDeductions.map((val, idx) => (
                      <div key={idx} className="relative">
                        <label className="text-xs text-gray-500 absolute -top-2 left-2 bg-white px-1">KR {idx + 1}</label>
                        <input 
                          type="number" 
                          step="0.05"
                          className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                          value={val}
                          onChange={(e) => {
                            const newArr = [...pDeductions];
                            newArr[idx] = Number(e.target.value);
                            setPDeductions(newArr);
                          }}
                        />
                        {pDeductions.length > 1 && (
                          <button 
                            type="button"
                            onClick={() => setPDeductions(pDeductions.filter((_, i) => i !== idx))}
                            className="absolute -right-2 -top-2 bg-red-100 text-red-600 rounded-full p-1 hover:bg-red-200"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                  {pDeductions.length > 1 && (
                    <p className="text-sm text-gray-500 mt-2">
                      Durchschnittlicher Abzug: <span className="font-bold">{calculateAverageENote(pDeductions).toFixed(3)}</span>
                    </p>
                  )}
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">D-Note (Schwierigkeit)</label>
                      <button 
                        type="button" 
                        onClick={() => setShowDCalculator(!showDCalculator)}
                        className="text-xs text-blue-600 hover:text-blue-800"
                      >
                        {showDCalculator ? 'Manuelle Eingabe' : 'D-Note berechnen'}
                      </button>
                    </div>
                    {showDCalculator ? (
                      <div className="bg-blue-50 p-3 rounded-md border border-blue-100 space-y-3">
                        <div>
                          <label className="block text-xs text-gray-600">Kompositionsanforderungen (EG) max 2.0</label>
                          <input 
                            type="number" step="0.5" max="2.0" min="0"
                            className="mt-1 block w-full p-2 border border-gray-300 rounded text-sm"
                            value={lkEg} onChange={(e) => setLkEg(Number(e.target.value))}
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-gray-600">Elementwerte (Top 8)</label>
                          <input 
                            type="number" step="0.1" min="0"
                            className="mt-1 block w-full p-2 border border-gray-300 rounded text-sm"
                            value={lkElements} onChange={(e) => setLkElements(Number(e.target.value))}
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-gray-600">Verbindungswerte (CV)</label>
                          <input 
                            type="number" step="0.1" min="0"
                            className="mt-1 block w-full p-2 border border-gray-300 rounded text-sm"
                            value={lkCv} onChange={(e) => setLkCv(Number(e.target.value))}
                          />
                        </div>
                        <div className="pt-2 border-t border-blue-200 flex justify-between font-bold text-blue-800">
                          <span>Gesamt D-Note:</span>
                          <span>{lkD.toFixed(2)}</span>
                        </div>
                      </div>
                    ) : (
                      <input 
                        type="number" step="0.1"
                        className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                        value={lkD} onChange={(e) => setLkD(Number(e.target.value))}
                      />
                    )}
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Neutrale Abzüge</label>
                    <input 
                      type="number" step="0.1"
                      className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                      value={lkNeutral} onChange={(e) => setLkNeutral(Number(e.target.value))}
                    />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <label className="block text-sm font-medium text-gray-700">E-Noten (Ausführung)</label>
                    <button 
                      type="button" 
                      onClick={() => setLkENotes([...lkENotes, 0])}
                      className="text-sm text-blue-600 hover:text-blue-800 flex items-center"
                    >
                      <Plus className="w-4 h-4 mr-1" /> KR hinzufügen
                    </button>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {lkENotes.map((val, idx) => (
                      <div key={idx} className="relative">
                        <label className="text-xs text-gray-500 absolute -top-2 left-2 bg-white px-1">E{idx + 1}</label>
                        <input 
                          type="number" step="0.05" max="10"
                          className="mt-1 block w-full p-3 border border-gray-300 rounded-md"
                          value={val}
                          onChange={(e) => {
                            const newArr = [...lkENotes];
                            newArr[idx] = Number(e.target.value);
                            setLkENotes(newArr);
                          }}
                        />
                        {lkENotes.length > 1 && (
                          <button 
                            type="button"
                            onClick={() => setLkENotes(lkENotes.filter((_, i) => i !== idx))}
                            className="absolute -right-2 -top-2 bg-red-100 text-red-600 rounded-full p-1 hover:bg-red-200"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                  {lkENotes.length > 1 && (
                    <p className="text-sm text-gray-500 mt-2">
                      E-Note (berechnet): <span className="font-bold">{calculateAverageENote(lkENotes).toFixed(3)}</span>
                    </p>
                  )}
                </div>
              </div>
            )}

            <div className="flex items-center justify-between pt-4 border-t border-gray-100">
              <div className="text-xl font-bold text-gray-800">
                Endwert: {mode === CompetitionMode.P_STUFEN 
                  ? Math.max(0, dNote - calculateAverageENote(pDeductions)).toFixed(3)
                  : Math.max(0, lkD + calculateAverageENote(lkENotes) - lkNeutral).toFixed(3)
                }
              </div>
              <button 
                type="submit" 
                disabled={!canSubmitScore}
                className="bg-green-600 hover:bg-green-700 text-white font-bold py-3 px-8 rounded-lg shadow-md transition-transform transform hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Speichern
              </button>
            </div>
          </form>
        </Card>
      )}

      {message && (
        <div className={`p-4 rounded-md flex items-center ${message.type === 'success' ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
          {message.type === 'success' ? <CircleCheck className="mr-2" /> : <TriangleAlert className="mr-2" />}
          {message.text}
        </div>
      )}
    </div>
  );
};