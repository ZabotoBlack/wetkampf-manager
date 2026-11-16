import React, { useEffect, useState } from 'react';
import { Activity, Building2, ChevronRight, ClipboardCheck, Gavel } from 'lucide-react';
import { wk } from '../services/wkApi';
import { ROLE_LABEL } from '../services/wkText';
import type { StaffRole, WkMe } from '../types';

const AREAS = [
  {
    href: '#/kampfrichter',
    icon: <Gavel className="w-8 h-8" aria-hidden />,
    title: 'Kampfrichter',
    text: 'Mit der PIN oder dem QR-Code von deinem Platzzettel anmelden.',
    color: 'bg-emerald-600',
  },
  {
    href: '#/verein',
    icon: <Building2 className="w-8 h-8" aria-hidden />,
    title: 'Verein',
    text: 'Turnerinnen, Musik und Kampfrichter über den Einladungslink melden.',
    color: 'bg-amber-500',
  },
  {
    href: '#/buero',
    icon: <ClipboardCheck className="w-8 h-8" aria-hidden />,
    title: 'Wettkampfbüro',
    text: 'Wettkampfleitung, Kampfrichtereinsatzleitung, Schiedsgericht und Rechenbüro.',
    color: 'bg-blue-700',
  },
];

function resume(me: WkMe): { href: string; text: string } {
  if (me.kind === 'seat') return { href: '#/kampfrichter', text: `Weiter als ${me.name}` };
  if (me.kind === 'club') return { href: '#/verein', text: `Weiter als ${me.club}` };
  return { href: '#/buero', text: `Weiter als ${me.name} (${ROLE_LABEL[me.role as StaffRole] ?? me.role})` };
}

export const Start: React.FC = () => {
  const [me, setMe] = useState<WkMe | null>(null);
  useEffect(() => {
    wk.me().then(setMe).catch(() => setMe(null));
  }, []);

  return (
    <div className="min-h-screen bg-gradient-to-b from-blue-700 to-blue-900 flex flex-col">
      <header className="px-4 pt-10 pb-6 text-center text-white">
        <Activity className="w-12 h-12 mx-auto mb-3" aria-hidden />
        <h1 className="text-2xl md:text-3xl font-bold">Turnwettkampf-Manager</h1>
        <p className="text-blue-100 mt-1">Wer bist du?</p>
      </header>
      <main className="flex-1 w-full max-w-3xl mx-auto px-4 pb-10">
        {me && (
          <a href={resume(me).href}
            className="mb-4 flex items-center justify-between gap-3 rounded-xl bg-white/15 text-white px-4 py-3 hover:bg-white/25 focus:outline-none focus-visible:ring-4 focus-visible:ring-white/60">
            <span className="font-medium">{resume(me).text}</span>
            <ChevronRight className="w-5 h-5" aria-hidden />
          </a>
        )}
        <ul className="grid gap-3 md:grid-cols-3">
          {AREAS.map(area => (
            <li key={area.href}>
              <a href={area.href}
                className="h-full flex md:flex-col items-center md:items-start gap-4 rounded-2xl bg-white p-4 md:p-5 shadow-lg hover:shadow-xl transition-shadow focus:outline-none focus-visible:ring-4 focus-visible:ring-white/70">
                <span className={`${area.color} text-white rounded-xl p-3 shrink-0`}>{area.icon}</span>
                <span className="flex-1">
                  <span className="block text-lg font-bold text-gray-900">{area.title}</span>
                  <span className="block text-sm text-gray-600 mt-0.5">{area.text}</span>
                </span>
                <ChevronRight className="w-6 h-6 text-gray-400 md:hidden" aria-hidden />
              </a>
            </li>
          ))}
        </ul>
        <p className="text-center mt-8">
          <a href="#/liga" className="text-sm text-blue-100 underline hover:text-white">
            Vereinsliga (bisherige Oberfläche mit 4-stelliger PIN)
          </a>
        </p>
      </main>
    </div>
  );
};
