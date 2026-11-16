// Printable lists of the competition office: plain pages (no app chrome) that the browser
// prints or saves as PDF. #/buero/<competition>/druck/<doc>?dg=1&classes=W26,W27
import React, { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Printer } from 'lucide-react';
import { Alert, Button, Spinner } from '../../components/ui';
import { navigate } from '../../services/router';
import { wk } from '../../services/wkApi';
import { fmt, fmtDate, fmtDateTime, fullName } from '../../services/wkText';
import type { WkCompetition, WkEntry, WkPanel, WkResultRow, WkTitle } from '../../types';

export type PrintDoc = 'startliste' | 'kampfrichter' | 'ergebnisse' | 'siegerehrung' | 'teilnehmer';

export const PRINT_DOCS: Record<PrintDoc, string> = {
  startliste: 'Startlisten',
  kampfrichter: 'Kampfrichterzettel',
  ergebnisse: 'Ergebnislisten',
  siegerehrung: 'Siegerehrung',
  teilnehmer: 'Teilnehmerliste',
};

export const printLink = (cid: string, doc: PrintDoc, params: Record<string, string | undefined> = {}) => {
  const query = new URLSearchParams(Object.entries(params).filter((p): p is [string, string] => !!p[1])).toString();
  return `/buero/${encodeURIComponent(cid)}/druck/${doc}${query ? `?${query}` : ''}`;
};

interface Data {
  competition: WkCompetition;
  entries: Map<string, WkEntry>;
  panels: WkPanel[];
  results: Record<string, WkResultRow[]>;
  titles: Record<string, WkTitle>;
}

const needs = (doc: PrintDoc) => ({
  panels: doc === 'startliste' || doc === 'kampfrichter',
  results: doc === 'ergebnisse' || doc === 'siegerehrung',
});

async function loadData(cid: string, doc: PrintDoc, classes: string[]): Promise<Data> {
  const competition = await wk.competition(cid);
  const need = needs(doc);
  const [entries, panels] = await Promise.all([
    wk.entries(cid).catch(() => [] as WkEntry[]),      // not every role may list entries
    need.panels ? wk.panels(cid) : Promise.resolve([] as WkPanel[]),
  ]);
  const results: Record<string, WkResultRow[]> = {};
  const titles: Record<string, WkTitle> = {};
  if (need.results) {
    const codes = classes.length ? classes : competition.classes.map(c => c.code);
    const rows = await Promise.all(codes.map(code => wk.results(cid, code)));
    // Without a selection, classes nobody entered are left out.
    codes.forEach((code, i) => { if (classes.length || rows[i].length) results[code] = rows[i]; });
    if (doc === 'ergebnisse' && !classes.length) {
      for (const name of Object.keys(competition.titles)) titles[name] = await wk.title(cid, name);
    }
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

  // Back to where the list was opened (Durchgänge or Drucken); a bookmarked list goes to Drucken.
  const back = () => (window.history.length > 1 ? window.history.back() : navigate(`/buero/${encodeURIComponent(cid)}/drucken`));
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
          <div className="bg-white shadow-sm rounded-xl p-4 sm:p-6 print:shadow-none print:rounded-none print:p-0 overflow-x-auto print:overflow-visible wk-doc">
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
const DocHeader: React.FC<{ competition: WkCompetition; title: string; sub?: React.ReactNode; stand: string; first: boolean }> = ({
  competition, title, sub, stand, first,
}) => (
  <header className={first ? 'mb-3' : 'mb-3 mt-12 print:mt-0 wk-break-before'}>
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

function yearsText(min: number | null, max: number | null): string {
  if (min && max) return min === max ? `Jahrgang ${min}` : `Jahrgang ${min}–${max}`;
  if (min) return `Jahrgang ${min} und jünger`;
  if (max) return `Jahrgang ${max} und älter`;
  return '';
}

const Empty: React.FC<{ children: React.ReactNode }> = ({ children }) => <p className="text-gray-500 py-6">{children}</p>;

const durchgaenge = (panels: WkPanel[], dg: number | null) =>
  [...new Set(panels.map(p => p.durchgang))].filter(d => dg === null || d === dg).sort((a, b) => a - b);

const panelsOf = (data: Data, d: number) =>
  data.panels.filter(p => p.durchgang === d).sort((a, b) => data.competition.apparatus.indexOf(a.apparatus) - data.competition.apparatus.indexOf(b.apparatus));

const eRoles = (panel: WkPanel) =>
  [...new Set(Object.values(panel.seats).flat())].filter(r => /^E\d$/.test(r)).sort((a, b) => a.localeCompare(b));

// ------------------------------------------------------------------ start lists
const StartLists: React.FC<{ data: Data; dg: number | null; stand: string }> = ({ data, dg, stand }) => {
  const list = durchgaenge(data.panels, dg);
  if (!list.length) return <Empty>Noch keine Durchgänge angelegt.</Empty>;
  return (
    <>
      {list.map((d, di) => panelsOf(data, d).map((panel, pi) => (
        <section key={panel.id}>
          <DocHeader competition={data.competition} title={`Startliste ${panel.apparatus}`} sub={`Durchgang ${d}`} stand={stand} first={di === 0 && pi === 0} />
          <EntryTable data={data} ids={panel.start_order} apparatus={panel.apparatus} />
        </section>
      )))}
    </>
  );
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
  const list = durchgaenge(data.panels, dg);
  if (!list.length) return <Empty>Noch keine Durchgänge angelegt.</Empty>;
  return (
    <>
      {list.map((d, di) => panelsOf(data, d).map((panel, pi) => {
        const es = eRoles(panel);
        const vault = panel.apparatus === 'Sprung';
        const blank = <Td className="h-8 min-w-[3.5rem]" />;
        return (
          <section key={panel.id}>
            <DocHeader competition={data.competition} title={`Kampfrichterzettel ${panel.apparatus}`}
              sub={<>Durchgang {d} · Kampfgericht: {Object.entries(panel.seats).map(([s, r]) => (r.length > 1 ? `${s} (${r.join('+')})` : s)).join(', ')}</>}
              stand={stand} first={di === 0 && pi === 0} />
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <Th className="w-10">Nr.</Th><Th>Name / Verein</Th><Th>Kl.</Th><Th>Stufe</Th>
                  {vault && <Th>Sprung</Th>}
                  <Th>D</Th>
                  {es.map(r => <Th key={r}>{r}</Th>)}
                  <Th>ND</Th><Th>Endnote</Th>
                </tr>
              </thead>
              <tbody>
                {panel.start_order.map(id => {
                  const e = data.entries.get(id);
                  const attempts = vault ? [1, 2] : [1];
                  return attempts.map(a => (
                    <tr key={`${id}-${a}`} className="wk-page-break">
                      {a === 1 && <>
                        <Td rowSpan={attempts.length} className="wk-num">{e?.start_number ?? ''}</Td>
                        <Td rowSpan={attempts.length}><span className="font-medium">{e ? fullName(e) : id}</span><br /><span className="text-xs text-gray-600">{e?.club}</span></Td>
                        <Td rowSpan={attempts.length}>{e?.class_code}</Td>
                        <Td rowSpan={attempts.length}>{e?.levels[panel.apparatus] ?? ''}</Td>
                      </>}
                      {vault && <Td className="text-xs text-gray-600 whitespace-nowrap">{a}. Sprung</Td>}
                      {blank}
                      {es.map(r => <React.Fragment key={r}>{blank}</React.Fragment>)}
                      {blank}{blank}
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
      }))}
    </>
  );
};

// ------------------------------------------------------------------ results
const ResultLists: React.FC<{ data: Data; stand: string }> = ({ data, stand }) => {
  const codes = Object.keys(data.results);
  if (!codes.length) return <Empty>Noch keine Ergebnisse.</Empty>;
  const titleNames = Object.keys(data.titles);
  return (
    <>
      {codes.map((code, i) => {
        const rows = data.results[code];
        const cls = data.competition.classes.find(c => c.code === code);
        const provisional = rows.some(r => !r.complete);
        return (
          <section key={code}>
            <DocHeader competition={data.competition} title={`Ergebnisliste ${code}${provisional ? ' (vorläufig)' : ''}`}
              sub={cls && [cls.level, yearsText(cls.jahrgang_min, cls.jahrgang_max)].filter(Boolean).join(' · ')}
              stand={stand} first={i === 0} />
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
                  const row = Object.values(data.results).flat().find(r => r.entry_id === id);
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
      <DocHeader competition={data.competition} title="Siegerehrung" stand={stand} first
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
  const byClub = useMemo(() => {
    const groups = new Map<string, WkEntry[]>();
    for (const e of data.entries.values()) groups.set(e.club, [...(groups.get(e.club) ?? []), e]);
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b, 'de')).map(([club, list]) => [
      club, list.sort((a, b) => a.class_code.localeCompare(b.class_code) || a.last_name.localeCompare(b.last_name, 'de')),
    ] as const);
  }, [data]);
  if (!byClub.length) return <Empty>Noch keine Meldungen (oder keine Berechtigung für die Meldeliste).</Empty>;
  return (
    <>
      <DocHeader competition={data.competition} title="Teilnehmerliste" stand={stand} first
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
