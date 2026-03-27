import React, { useEffect, useState } from 'react';
import { Card } from '../components/Card';
import { getRankings, getTeamRankings } from '../services/dataService';
import { Gymnast, Team } from '../types';
import { Printer } from 'lucide-react';

export const Rankings: React.FC = () => {
  const [individualRankings, setIndividualRankings] = useState<(Gymnast & { totalScore: number })[]>([]);
  const [teamRankings, setTeamRankings] = useState<(Team & { totalScore: number })[]>([]);
  const [activeTab, setActiveTab] = useState<'individual' | 'team'>('individual');

  useEffect(() => {
    // Refresh every 5s for live feel in demo
    const fetchData = () => {
      getRankings(10).then(setIndividualRankings);
      getTeamRankings(3).then(setTeamRankings); // "Best 3" logic from prompt
    };
    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, []);

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center mb-8 print:hidden max-w-4xl mx-auto">
        <div className="flex space-x-4">
          <button
            onClick={() => setActiveTab('individual')}
            className={`px-6 py-2 rounded-full font-bold transition-colors ${activeTab === 'individual' ? 'bg-blue-600 text-white' : 'bg-white text-gray-600 hover:bg-gray-100'}`}
          >
            Einzelwertung
          </button>
          <button
            onClick={() => setActiveTab('team')}
            className={`px-6 py-2 rounded-full font-bold transition-colors ${activeTab === 'team' ? 'bg-blue-600 text-white' : 'bg-white text-gray-600 hover:bg-gray-100'}`}
          >
            Mannschaftswertung
          </button>
        </div>
        <button 
          onClick={handlePrint}
          className="bg-gray-800 hover:bg-gray-900 text-white px-4 py-2 rounded-lg flex items-center transition-colors"
        >
          <Printer className="w-4 h-4 mr-2" />
          Drucken
        </button>
      </div>

      {activeTab === 'individual' ? (
        <Card title="Einzel-Rangliste (Live)" className="max-w-4xl mx-auto">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Platz</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Name</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Verein</th>
                  <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Punkte</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {individualRankings.map((r, idx) => (
                  <tr key={r.id} className={idx < 3 ? 'bg-yellow-50/50' : ''}>
                    <td className="px-6 py-4 whitespace-nowrap font-bold text-gray-700">#{idx + 1}</td>
                    <td className="px-6 py-4 whitespace-nowrap">{r.name}</td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{r.club}</td>
                    <td className="px-6 py-4 whitespace-nowrap text-right font-mono font-bold">{r.totalScore.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card title="Mannschafts-Rangliste (Top 3 Scores summiert)" className="max-w-4xl mx-auto">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Platz</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Mannschaft</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Verein</th>
                  <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Gesamt</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {teamRankings.map((t, idx) => (
                  <tr key={t.id}>
                    <td className="px-6 py-4 whitespace-nowrap font-bold text-gray-700">#{idx + 1}</td>
                    <td className="px-6 py-4 whitespace-nowrap font-medium">{t.name}</td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{t.club}</td>
                    <td className="px-6 py-4 whitespace-nowrap text-right font-mono font-bold text-blue-600">{t.totalScore.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};