import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { getGymnasts, getSquads } from '../services/dataService';
import { Gymnast, Squad } from '../types';
import { Printer } from 'lucide-react';

export const StartList: React.FC = () => {
  const [gymnasts, setGymnasts] = useState<Gymnast[]>([]);
  const [squads, setSquads] = useState<Squad[]>([]);

  useEffect(() => {
    getGymnasts().then(setGymnasts);
    getSquads().then(setSquads);
  }, []);

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex justify-between items-center print:hidden">
        <h2 className="text-2xl font-bold text-gray-800">Startlisten (Riegen)</h2>
        <button 
          onClick={handlePrint}
          className="bg-gray-800 hover:bg-gray-900 text-white px-4 py-2 rounded-lg flex items-center transition-colors"
        >
          <Printer className="w-4 h-4 mr-2" />
          Drucken
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {squads.map(squad => {
          const squadGymnasts = gymnasts.filter(g => g.squadId === squad.id);
          return (
            <Card key={squad.id} title={`${squad.name} - Startgerät: ${squad.startingApparatus}`} className="break-inside-avoid">
              {squadGymnasts.length === 0 ? (
                <p className="text-gray-500 text-sm py-2">Keine Turner in dieser Riege.</p>
              ) : (
                <table className="min-w-full divide-y divide-gray-200">
                  <thead>
                    <tr>
                      <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 uppercase">Nr.</th>
                      <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 uppercase">Name</th>
                      <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 uppercase">Verein</th>
                      <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 uppercase">Klasse</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {squadGymnasts.map((g, idx) => (
                      <tr key={g.id}>
                        <td className="px-2 py-2 text-sm text-gray-500">{idx + 1}</td>
                        <td className="px-2 py-2 text-sm font-medium text-gray-900">{g.name}</td>
                        <td className="px-2 py-2 text-sm text-gray-500">{g.club}</td>
                        <td className="px-2 py-2 text-sm text-gray-500">{g.competitionClass || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>
          );
        })}
        {squads.length === 0 && (
          <p className="text-gray-500 italic col-span-2 text-center py-8">Noch keine Riegen angelegt.</p>
        )}
      </div>
    </div>
  );
};
