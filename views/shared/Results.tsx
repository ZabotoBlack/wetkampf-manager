import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Crown, Medal, Trophy } from 'lucide-react';
import { Alert, Badge, EmptyState, Section, Select, Spinner, cx } from '../../components/ui';
import { wk } from '../../services/wkApi';
import { useLiveEvents } from '../../services/wkHooks';
import { fmt } from '../../services/wkText';
import type { WkCompetition, WkResultRow, WkTitle } from '../../types';

const PLACE_STYLE: Record<number, string> = {
  1: 'bg-yellow-400 text-yellow-950',
  2: 'bg-gray-300 text-gray-900',
  3: 'bg-amber-600 text-white',
};

/** Live results per class (and the titles). ``ownClub`` is highlighted in the list. */
export const Results: React.FC<{ competition: WkCompetition; ownClub?: string | null; preferredClasses?: string[] }> = ({
  competition, ownClub, preferredClasses,
}) => {
  const cid = competition.id;
  const codes = competition.classes.map(c => c.code);
  const [classCode, setClassCode] = useState(() => preferredClasses?.find(c => codes.includes(c)) ?? codes[0] ?? '');
  const [rows, setRows] = useState<WkResultRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!classCode) return;
    try {
      setRows(await wk.results(cid, classCode));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, classCode]);

  useEffect(() => { setRows(null); void load(); }, [load]);
  useLiveEvents(cid, 5000, events => {
    if (events.some(e => e.type === 'score_published' || e.type === 'score_corrected')) void load();
  });

  return (
    <div className="flex flex-col gap-4">
      <Section title="Ergebnisse" actions={
        <label className="flex items-center gap-2 text-sm">
          <span className="sr-only sm:not-sr-only">Klasse</span>
          <Select value={classCode} onChange={e => setClassCode(e.target.value)} className="min-w-[140px]">
            {competition.classes.map(c => <option key={c.code} value={c.code}>{c.code}{c.level ? ` (${c.level})` : ''}</option>)}
          </Select>
        </label>}
        flush>
        {error && <div className="p-4"><Alert tone="error">{error}</Alert></div>}
        {!rows ? <Spinner /> : rows.length === 0 ? (
          <EmptyState icon={<Trophy className="w-12 h-12" />} title="Noch keine Wertungen in dieser Klasse" />
        ) : (
          <ResultTable rows={rows} apparatus={competition.apparatus} ownClub={ownClub} />
        )}
      </Section>
      {Object.keys(competition.titles).length > 0 && <Titles competition={competition} />}
    </div>
  );
};

const ResultTable: React.FC<{ rows: WkResultRow[]; apparatus: string[]; ownClub?: string | null }> = ({ rows, apparatus, ownClub }) => (
  <>
    {/* phones: cards */}
    <ol className="md:hidden divide-y divide-gray-100">
      {rows.map(r => (
        <li key={r.entry_id} className={cx('flex gap-3 px-4 py-3', r.club === ownClub && 'bg-amber-50')}>
          <span className={cx('shrink-0 w-10 h-10 rounded-full flex items-center justify-center font-bold wk-num',
            PLACE_STYLE[r.place] ?? 'bg-gray-100 text-gray-700')}>{r.place}</span>
          <div className="flex-1 min-w-0">
            <div className="flex items-baseline justify-between gap-2">
              <p className="font-semibold truncate">{r.name}</p>
              <p className="text-lg font-bold wk-num">{fmt(r.total)}</p>
            </div>
            <p className="text-sm text-gray-500 truncate">{r.club}{!r.complete && ' · vorläufig'}</p>
            <p className="text-xs text-gray-600 mt-1 flex flex-wrap gap-x-3 wk-num">
              {apparatus.map(a => <span key={a}>{a.slice(0, 3)} {fmt(r.scores[a])}</span>)}
            </p>
          </div>
        </li>
      ))}
    </ol>
    {/* tablets and larger: table */}
    <div className="hidden md:block overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="bg-gray-50 text-gray-600">
          <tr>
            <th scope="col" className="px-3 py-2 text-left w-14">Platz</th>
            <th scope="col" className="px-3 py-2 text-left">Name</th>
            <th scope="col" className="px-3 py-2 text-left">Verein</th>
            {apparatus.map(a => <th key={a} scope="col" className="px-3 py-2 text-right">{a}</th>)}
            <th scope="col" className="px-3 py-2 text-right">Gesamt</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {rows.map(r => (
            <tr key={r.entry_id} className={cx(r.club === ownClub && 'bg-amber-50')}>
              <td className="px-3 py-2">
                <span className={cx('inline-flex w-8 h-8 rounded-full items-center justify-center font-bold wk-num',
                  PLACE_STYLE[r.place] ?? 'bg-gray-100 text-gray-700')}>{r.place}</span>
              </td>
              <td className="px-3 py-2 font-medium">{r.name}{!r.complete && <Badge tone="warning" className="ml-2">vorläufig</Badge>}</td>
              <td className="px-3 py-2 text-gray-600">{r.club}</td>
              {apparatus.map(a => <td key={a} className="px-3 py-2 text-right wk-num">{fmt(r.scores[a])}</td>)}
              <td className="px-3 py-2 text-right font-bold wk-num">{fmt(r.total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </>
);

const Titles: React.FC<{ competition: WkCompetition }> = ({ competition }) => {
  const [titles, setTitles] = useState<Record<string, WkTitle>>({});
  const [names, setNames] = useState<Record<string, { name: string; club: string }>>({});
  const titleNames = useMemo(() => Object.keys(competition.titles), [competition]);

  const load = useCallback(async () => {
    const result: Record<string, WkTitle> = {};
    for (const name of titleNames) result[name] = await wk.title(competition.id, name);
    const codes = new Set(Object.values(competition.titles).flat(2));
    const lookup: Record<string, { name: string; club: string }> = {};
    for (const code of codes) {
      for (const row of await wk.results(competition.id, code)) lookup[row.entry_id] = { name: row.name, club: row.club };
    }
    setNames(lookup);
    setTitles(result);
  }, [competition, titleNames]);

  useEffect(() => { void load().catch(() => undefined); }, [load]);
  useLiveEvents(competition.id, 10_000, events => {
    if (events.some(e => e.type === 'score_published' || e.type === 'score_corrected')) void load().catch(() => undefined);
  });

  return (
    <Section title="Titel">
      <ul className="grid gap-3 sm:grid-cols-2">
        {titleNames.map(name => {
          const t = titles[name];
          return (
            <li key={name} className="rounded-lg border border-gray-200 p-3">
              <p className="text-sm font-semibold text-gray-600 flex items-center gap-1">
                <Crown className="w-4 h-4 text-yellow-500" aria-hidden />{name}
              </p>
              {!t ? <p className="text-gray-400">…</p> : t.level_index === null ? (
                <p className="text-gray-500">Noch keine Wertungen</p>
              ) : (
                <>
                  {t.holders.map(id => (
                    <p key={id} className="font-semibold flex items-center gap-1">
                      <Medal className="w-4 h-4 text-yellow-600" aria-hidden />{names[id]?.name ?? id}
                      <span className="font-normal text-gray-500 text-sm">· {names[id]?.club}</span>
                    </p>
                  ))}
                  <p className="text-xs text-gray-500 mt-1">
                    aus {competition.titles[name][t.level_index].join(', ')}{t.tie && ' · Gleichstand: Entscheidung durch die Wettkampfleitung'}
                  </p>
                </>
              )}
            </li>
          );
        })}
      </ul>
    </Section>
  );
};
