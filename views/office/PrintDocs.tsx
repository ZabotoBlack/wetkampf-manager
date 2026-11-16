// Printable lists of the competition office: plain pages (no app chrome) that the browser
// prints or saves as PDF. #/buero/<competition>/druck/<doc>?dg=1&classes=W26,W27
import React, { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Printer } from 'lucide-react';
import { Alert, Button, Spinner } from '../../components/ui';
import { navigate } from '../../services/router';
import { q, wk } from '../../services/wkApi';
import { durchgaenge, eRoles, fmt, fmtDate, fmtDateTime, fullName, seatSummary, yearRange } from '../../services/wkText';
import type { WkCompetition, WkEntry, WkPanel, WkResultRow, WkTitle } from '../../types';

export type PrintDoc = 'startliste' | 'kampfrichter' | 'ergebnisse' | 'siegerehrung' | 'teilnehmer';

export const PRINT_DOCS: Record<PrintDoc, string> = {
  startliste: 'Startlisten',
  kampfrichter: 'Kampfrichterzettel',
  ergebnisse: 'Ergebnislisten',
  siegerehrung: 'Siegerehrung',
  teilnehmer: 'Teilnehmerliste',
};

/** ``back``: the office section the list returns to (default: Drucken). */
export const printLink = (cid: string, doc: PrintDoc, params: { dg?: number | string; classes?: string; back?: string } = {}) =>
  `/buero/${encodeURIComponent(cid)}/druck/${doc}${q(params)}`;

interface Data {
  competition: WkCompetition;
  entries: Map<string, WkEntry>;
  panels: WkPanel[];
  results: Record<string, WkResultRow[]>;
  titles: Record<string, WkTitle>;
}

async function loadData(cid: string, doc: PrintDoc, classes: string[]): Promise<Data> {
  const byPanel = doc === 'startliste' || doc === 'kampfrichter';
  const [competition, entries, panels] = await Promise.all([
    wk.competition(cid),
    // not every role may list entries
    byPanel || doc === 'teilnehmer' ? wk.entries(cid).catch(() => [] as WkEntry[]) : Promise.resolve([] as WkEntry[]),
    byPanel ? wk.panels(cid) : Promise.resolve([] as WkPanel[]),
  ]);
  const results: Record<string, WkResultRow[]> = {};
  const titles: Record<string, WkTitle> = {};
  if (doc === 'ergebnisse' || doc === 'siegerehrung') {
    const codes = classes.length ? classes : competition.classes.map(c => c.code);
    const names = doc === 'ergebnisse' && !classes.length ? Object.keys(competition.titles) : [];
    const [rows, held] = await Promise.all([
      Promise.all(codes.map(code => wk.results(cid, code))),
      Promise.all(names.map(name => wk.title(cid, name))),
    ]);
    // Without a selection, classes nobody entered are left out.
    codes.forEach((code, i) => { if (classes.length || rows[i].length) results[code] = rows[i]; });
    names.forEach((name, i) => { titles[name] = held[i]; });
  }
  return { competition, entries: new Map(entries.map(e => [e.id, e])), panels, results, titles };
}

export const PrintView: React.FC<{ cid: string; doc: string | undefined; query: URLSearchParams }> = ({ cid, doc, query }) => {
  const kind = (doc && doc in PRINT_DOCS ? doc : 'startliste') as PrintDoc;
  const dg = query.get('dg') ? Number(query.get('dg')) : null;
  const classesParam = query.get('classes') ?? '';
  const classes = useMemo(() => classesParam.split(',').filter(Boolean), [classesParam]);
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stand] = useState(() => new Date().toISOString());

  useEffect(() => {
    setData(null);
    loadData(cid, kind, classes).then(setData).catch(err => setError(err instanceof Error ? err.message : String(err)));
  }, [cid, kind, classes]);

  useEffect(() => {
    if (data) document.title = `${PRINT_DOCS[kind]} · ${data.competition.name}`;
    return () => { document.title = 'Turnwettkampf-Manager'; };
  }, [data, kind]);

  const back = () => navigate(`/buero/${encodeURIComponent(cid)}/${query.get('back') ?? 'drucken'}`);
  return (
    <div className="min-h-screen bg-gray-100 print:bg-white">
      <div className="print:hidden sticky top-0 z-10 bg-white border-b border-gray-200">
        <div className="max-w-5xl mx-auto px-4 py-2 flex items-center gap-2">
          <Button variant="ghost" size="sm" icon={<ArrowLeft className="w-5 h-5" aria-hidden />} onClick={back}>Zurück</Button>
          <h1 className="flex-1 min-w-0 truncate font-semibold">{PRINT_DOCS[kind]}</h1>
          <Button icon={<Printer className="w-5 h-5" aria-hidden />} disabled={!data} onClick={() => window.print()}>Drucken / PDF</Button>
        </div>
      </div>
      <main className="max-w-5xl mx-auto p-4 print:p-0 print:max-w-none">
        {error && <Alert tone="error">{error}</Alert>}
        {!data ? (!error && <Spinner />) : (
          <div className="bg-white shadow-sm rounded-xl p-4 sm:p-6 print:shadow-none print:rounded-none print:p-0 overflow-x-auto print:overflow-visible print:text-black wk-doc">
            {kind === 'startliste' && <StartLists data={data} dg={dg} stand={stand} />}
            {kind === 'kampfrichter' && <JudgeSheets data={data} dg={dg} stand={stand} />}
            {kind === 'ergebnisse' && <ResultLists data={data} stand={stand} />}
            {kind === 'siegerehrung' && <Ceremony data={data} stand={stand} />}
            {kind === 'teilnehmer' && <Participants data={data} stand={stand} />}
          </div>
        )}
      </main>
    </div>
  );
};

// ------------------------------------------------------------------ building blocks
// Every further <section> that starts with a DocHeader begins a new sheet (index.css).
const DocHeader: React.FC<{ competition: WkCompetition; title: string; sub?: React.ReactNode; stand: string }> = ({
  competition, title, sub, stand,
}) => (
  <header className="mb-3">
    <p className="text-xs text-gray-600 flex justify-between gap-4">
      <span>{competition.name}{competition.date ? ` · ${fmtDate(competition.date)}` : ''}</span>
      <span>Stand: {fmtDateTime(stand)}</span>
    </p>
    <h2 className="text-xl font-bold mt-1">{title}</h2>
    {sub && <p className="text-sm text-gray-700">{sub}</p>}
  </header>
);

const Th: React.FC<React.ThHTMLAttributes<HTMLTableCellElement>> = ({ className = '', ...rest }) => (
  <th className={`border border-gray-400 px-1.5 py-1 text-left text-xs font-semibold bg-gray-100 ${className}`} {...rest} />
);
const Td: React.FC<React.TdHTMLAttributes<HTMLTableCellElement>> = ({ className = '', ...rest }) => (
  <td className={`border border-gray-400 px-1.5 py-1 text-sm align-top ${className}`} {...rest} />
);

const Empty: React.FC<{ children: React.ReactNode }> = ({ children }) => <p className="text-gray-500 py-6">{children}</p>;

/** The panels to print: one Durchgang (or all), each in apparatus order. */
const panelsToPrint = (data: Data, dg: number | null) => {
  const order = data.competition.apparatus;
  return durchgaenge(data.panels).filter(d => dg === null || d === dg).flatMap(d => data.panels
    .filter(p => p.durchgang === d)
    .sort((a, b) => order.indexOf(a.apparatus) - order.indexOf(b.apparatus)));
};

const NO_PANELS = <Empty>Noch keine Durchgänge angelegt.</Empty>;

// ------------------------------------------------------------------ start lists
const StartLists: React.FC<{ data: Data; dg: number | null; stand: string }> = ({ data, dg, stand }) => {
  const panels = panelsToPrint(data, dg);
  if (!panels.length) return NO_PANELS;
  return panels.map(panel => (
    <section key={panel.id}>
      <DocHeader competition={data.competition} title={`Startliste ${panel.apparatus}`} sub={`Durchgang ${panel.durchgang}`} stand={stand} />
      <EntryTable data={data} ids={panel.start_order} apparatus={panel.apparatus} />
    </section>
  ));
};

const EntryTable: React.FC<{ data: Data; ids: string[]; apparatus: string }> = ({ data, ids, apparatus }) => (
  <table className="w-full border-collapse mb-6">
    <thead>
      <tr><Th className="w-8">#</Th><Th className="w-12">Nr.</Th><Th>Name</Th><Th>Verein</Th><Th>Klasse</Th><Th>Stufe</Th></tr>
    </thead>
    <tbody>
      {ids.map((id, i) => {
        const e = data.entries.get(id);
        return (
          <tr key={id} className="wk-page-break">
            <Td className="wk-num">{i + 1}</Td>
            <Td className="wk-num">{e?.start_number ?? ''}</Td>
            <Td className="font-medium">{e ? fullName(e) : id}</Td>
            <Td>{e?.club}</Td>
            <Td>{e?.class_code}</Td>
            <Td>{e?.levels[apparatus] ?? ''}</Td>
          </tr>
        );
      })}
    </tbody>
  </table>
);

// ------------------------------------------------------------------ paper judge sheets
const JudgeSheets: React.FC<{ data: Data; dg: number | null; stand: string }> = ({ data, dg, stand }) => {
  const panels = panelsToPrint(data, dg);
  if (!panels.length) return NO_PANELS;
  return panels.map(panel => {
    const marks = ['D', ...eRoles(panel.seats), 'ND', 'Endnote'];     // the columns the judges fill in
    const vault = panel.apparatus === 'Sprung';
    const attempts = vault ? [1, 2] : [1];
    return (
          <section key={panel.id}>
            <DocHeader competition={data.competition} title={`Kampfrichterzettel ${panel.apparatus}`}
              sub={`Durchgang ${panel.durchgang} · Kampfgericht: ${seatSummary(panel.seats, ', ')}`} stand={stand} />
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <Th className="w-10">Nr.</Th><Th>Name / Verein</Th><Th>Kl.</Th><Th>Stufe</Th>
                  {vault && <Th>Sprung</Th>}
                  {marks.map(m => <Th key={m}>{m}</Th>)}
                </tr>
              </thead>
              <tbody>
                {panel.start_order.map(id => {
                  const e = data.entries.get(id);
                  return attempts.map(a => (
                    <tr key={`${id}-${a}`} className="wk-page-break">
                      {a === 1 && <>
                        <Td rowSpan={attempts.length} className="wk-num">{e?.start_number ?? ''}</Td>
                        <Td rowSpan={attempts.length}><span className="font-medium">{e ? fullName(e) : id}</span><br /><span className="text-xs text-gray-600">{e?.club}</span></Td>
                        <Td rowSpan={attempts.length}>{e?.class_code}</Td>
                        <Td rowSpan={attempts.length}>{e?.levels[panel.apparatus] ?? ''}</Td>
                      </>}
                      {vault && <Td className="text-xs text-gray-600 whitespace-nowrap">{a}. Sprung</Td>}
                      {marks.map(m => <Td key={m} className="h-8 min-w-[3.5rem]" />)}
                    </tr>
                  ));
                })}
              </tbody>
            </table>
            <div className="grid grid-cols-2 gap-8 mt-8 text-xs text-gray-600 wk-page-break">
              <p className="border-t border-gray-500 pt-1">Unterschrift D1</p>
              <p className="border-t border-gray-500 pt-1">Eingegeben (Rechenbüro)</p>
            </div>
          </section>
    );
  });
};

// ------------------------------------------------------------------ results
const ResultLists: React.FC<{ data: Data; stand: string }> = ({ data, stand }) => {
  const codes = Object.keys(data.results);
  if (!codes.length) return <Empty>Noch keine Ergebnisse.</Empty>;
  const titleNames = Object.keys(data.titles);
  const rowOf = new Map(Object.values(data.results).flat().map(r => [r.entry_id, r]));
  return (
    <>
      {codes.map(code => {
        const rows = data.results[code];
        const cls = data.competition.classes.find(c => c.code === code);
        const provisional = rows.some(r => !r.complete);
        return (
          <section key={code}>
            <DocHeader competition={data.competition} title={`Ergebnisliste ${code}${provisional ? ' (vorläufig)' : ''}`}
              sub={cls && [cls.level, yearRange(cls, 'Jahrgang', '')].filter(Boolean).join(' · ')} stand={stand} />
            {rows.length === 0 ? <Empty>Keine Teilnehmer.</Empty> : (
              <table className="w-full border-collapse mb-6">
                <thead>
                  <tr>
                    <Th className="w-10">Platz</Th><Th>Name</Th><Th>Verein</Th>
                    {data.competition.apparatus.map(a => <Th key={a} className="text-right">{a}</Th>)}
                    <Th className="text-right">Gesamt</Th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map(r => (
                    <tr key={r.entry_id} className="wk-page-break">
                      <Td className="wk-num font-semibold">{r.complete ? `${r.place}.` : ''}</Td>
                      <Td className="font-medium">{r.name}</Td>
                      <Td>{r.club}</Td>
                      {data.competition.apparatus.map(a => <Td key={a} className="text-right wk-num">{fmt(r.scores[a] ?? null)}</Td>)}
                      <Td className="text-right wk-num font-semibold">{fmt(r.total)}</Td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {provisional && <p className="text-xs text-gray-600 -mt-4 mb-6">Vorläufig: noch nicht alle Wertungen freigegeben. Ohne Platz = unvollständig.</p>}
          </section>
        );
      })}
      {titleNames.length > 0 && (
        <section className="wk-page-break">
          <h2 className="text-lg font-bold mt-2 mb-2">Titel</h2>
          <table className="w-full border-collapse">
            <tbody>
              {titleNames.map(name => {
                const t = data.titles[name];
                const holders = t.holders.map(id => {
                  const row = rowOf.get(id);
                  return row ? `${row.name} (${row.club})` : id;
                });
                return (
                  <tr key={name}>
                    <Td className="font-semibold w-1/3">{name}</Td>
                    <Td>{t.level_index === null ? '–' : holders.join(', ')}{t.tie ? ' · Gleichstand' : ''}</Td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
};

// ------------------------------------------------------------------ award ceremony
const MEDAL = ['Gold', 'Silber', 'Bronze'];

const Ceremony: React.FC<{ data: Data; stand: string }> = ({ data, stand }) => {
  const codes = Object.keys(data.results);
  const podium = codes.map(code => ({ code, rows: data.results[code].filter(r => r.complete && r.place <= 3) }));
  const counts = [1, 2, 3].map(p => podium.reduce((s, c) => s + c.rows.filter(r => r.place === p).length, 0));
  const open = codes.filter(code => data.results[code].some(r => !r.complete));
  return (
    <>
      <DocHeader competition={data.competition} title="Siegerehrung" stand={stand}
        sub={`Medaillen: ${counts.map((n, i) => `${n} × ${MEDAL[i]}`).join(' · ')}`} />
      {open.length > 0 && <p className="text-sm mb-3 border border-gray-400 rounded p-2">Noch nicht vollständig gewertet: {open.join(', ')}</p>}
      {podium.map(({ code, rows }) => (
        <section key={code} className="wk-page-break mb-4">
          <h3 className="font-bold border-b border-gray-400 mb-1">{code}</h3>
          {rows.length === 0 ? <p className="text-sm text-gray-500">Noch keine Platzierten.</p> : (
            <table className="w-full border-collapse">
              <tbody>
                {[...rows].reverse().map(r => (     // announced from 3rd to 1st
                  <tr key={r.entry_id}>
                    <Td className="w-20 font-semibold">{r.place}. {MEDAL[r.place - 1]}</Td>
                    <Td className="font-medium">{r.name}</Td>
                    <Td>{r.club}</Td>
                    <Td className="text-right wk-num w-24">{fmt(r.total)}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      ))}
    </>
  );
};

// ------------------------------------------------------------------ participants by club
const Participants: React.FC<{ data: Data; stand: string }> = ({ data, stand }) => {
  const groups = new Map<string, WkEntry[]>();
  for (const e of data.entries.values()) {
    const list = groups.get(e.club);
    if (list) list.push(e);
    else groups.set(e.club, [e]);
  }
  const byClub = [...groups.entries()].sort(([a], [b]) => a.localeCompare(b, 'de')).map(([club, list]) => [
    club, list.sort((a, b) => a.class_code.localeCompare(b.class_code) || a.last_name.localeCompare(b.last_name, 'de')),
  ] as const);
  if (!byClub.length) return <Empty>Noch keine Meldungen (oder keine Berechtigung für die Meldeliste).</Empty>;
  return (
    <>
      <DocHeader competition={data.competition} title="Teilnehmerliste" stand={stand}
        sub={`${data.entries.size} Meldungen aus ${byClub.length} Vereinen`} />
      {byClub.map(([club, list]) => (
        <section key={club} className="mb-4">
          <h3 className="font-bold border-b border-gray-400 mb-1">{club} <span className="font-normal text-sm text-gray-600">({list.length})</span></h3>
          <table className="w-full border-collapse">
            <thead><tr><Th className="w-12">Nr.</Th><Th>Name</Th><Th className="w-16">Jg.</Th><Th className="w-20">Klasse</Th><Th className="w-10">✓</Th></tr></thead>
            <tbody>
              {list.map(e => (
                <tr key={e.id} className="wk-page-break">
                  <Td className="wk-num">{e.start_number ?? ''}</Td>
                  <Td className="font-medium">{fullName(e)}</Td>
                  <Td className="wk-num">{e.birth_year}</Td>
                  <Td>{e.class_code}</Td>
                  <Td />
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </>
  );
};
