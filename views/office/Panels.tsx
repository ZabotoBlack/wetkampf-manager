import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, KeyRound, ListOrdered, Plus, Printer, Wand2, X } from 'lucide-react';
import { QrCode } from '../../components/QrCode';
import { useToast } from '../../components/Toast';
import {
  Alert, Badge, Button, EmptyState, Field, Input, Section, Segmented, Select, Sheet, Spinner,
} from '../../components/ui';
import { absoluteLink, navigate } from '../../services/router';
import { wk } from '../../services/wkApi';
import { fullName, gymnastsWord } from '../../services/wkText';
import type { OfficeProps } from './OfficeApp';
import { printLink } from './PrintDocs';
import type { WkCompetition, WkEntry, WkPanel } from '../../types';

type Mode = 'devices' | 'paper';
interface PanelSetup { mode: Mode; eCount: number; withD2: boolean; d1AlsoE: boolean }

/** Seats of a panel: one role per seat, optionally D1 also gives the first E-mark (small panels). */
export function seatsFor({ eCount, withD2, d1AlsoE }: PanelSetup): Record<string, string[]> {
  const eRoles = ['E1', 'E2', 'E3', 'E4'].slice(0, eCount);
  const seats: Record<string, string[]> = { D1: d1AlsoE ? ['D1', eRoles.shift()!] : ['D1'] };
  if (withD2) seats.D2 = ['D2'];
  for (const role of eRoles) seats[role] = [role];
  return seats;
}

/** Olympic rotation: Riege i starts at apparatus i; at apparatus a, round r is Riege (a − r) mod n. */
export function rotationOrder(riegen: string[][], apparatusIndex: number, count: number): string[] {
  const order: string[] = [];
  for (let round = 0; round < count; round++) {
    const riege = riegen[(apparatusIndex - round + count) % count];
    if (riege) order.push(...riege);
  }
  return order;
}

const seatSummary = (seats: Record<string, string[]>) =>
  Object.entries(seats).map(([seat, roles]) => (roles.length > 1 || roles[0] !== seat ? `${seat} (${roles.join('+')})` : seat)).join(' · ');

export const Panels: React.FC<OfficeProps> = ({ competition }) => {
  const cid = competition.id;
  const [panels, setPanels] = useState<WkPanel[] | null>(null);
  const [entries, setEntries] = useState<WkEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sheet, setSheet] = useState<{ kind: 'wizard' } | { kind: 'manual' } | { kind: 'order'; panel: WkPanel }
    | { kind: 'pins'; panels: WkPanel[] } | null>(null);

  const load = useCallback(async () => {
    try {
      const [p, e] = await Promise.all([wk.panels(cid), wk.entries(cid)]);
      setPanels(p);
      setEntries(e);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid]);
  useEffect(() => { void load(); }, [load]);

  const byDg = useMemo(() => {
    const groups = new Map<number, WkPanel[]>();
    for (const p of panels ?? []) groups.set(p.durchgang, [...(groups.get(p.durchgang) ?? []), p]);
    return [...groups.entries()].sort((a, b) => a[0] - b[0]);
  }, [panels]);
  const missingNumbers = entries.some(e => e.start_number === null);
  const close = () => setSheet(null);

  return (
    <div className="flex flex-col gap-4">
      {error && <Alert tone="error">{error}</Alert>}
      <Section title="Durchgänge und Kampfgerichte" actions={<>
        <Button size="sm" variant="secondary" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setSheet({ kind: 'manual' })}>Einzeln</Button>
        <Button size="sm" icon={<Wand2 className="w-4 h-4" aria-hidden />} onClick={() => setSheet({ kind: 'wizard' })} disabled={!entries.length}>Durchgang einrichten</Button>
      </>}>
        <p className="text-sm text-gray-600">
          „Durchgang einrichten“ bildet Riegen, verteilt sie olympisch auf die Geräte und legt pro Gerät ein Kampfgericht mit
          Startreihenfolge an. Danach PINs drucken und verteilen.
        </p>
        {missingNumbers && entries.length > 0 && (
          <Alert tone="info" className="mt-3">Tipp: Erst Startnummern vergeben (Übersicht), dann stehen sie auch auf den Kampfrichter-Bildschirmen.</Alert>
        )}
      </Section>

      {!panels ? <Spinner /> : byDg.length === 0 ? (
        <Section><EmptyState icon={<ListOrdered className="w-12 h-12" />} title="Noch keine Kampfgerichte">
          {entries.length ? 'Starte mit „Durchgang einrichten“.' : `Erst wenn ${gymnastsWord(competition)} gemeldet sind, können Riegen gebildet werden.`}
        </EmptyState></Section>
      ) : byDg.map(([dg, list]) => (
        <Section key={dg} flush title={`Durchgang ${dg}`} actions={<>
          <Button size="sm" variant="ghost" icon={<Printer className="w-4 h-4" aria-hidden />}
            onClick={() => navigate(printLink(cid, 'startliste', { dg: String(dg) }))}>Startliste</Button>
          <Button size="sm" variant="ghost" icon={<Printer className="w-4 h-4" aria-hidden />}
            onClick={() => navigate(printLink(cid, 'kampfrichter', { dg: String(dg) }))}>KR-Zettel</Button>
          {list.some(p => p.mode === 'devices') && (
            <Button size="sm" variant="secondary" icon={<KeyRound className="w-4 h-4" aria-hidden />}
              onClick={() => setSheet({ kind: 'pins', panels: list.filter(p => p.mode === 'devices') })}>PINs für DG {dg}</Button>)}
        </>}>
          <ul className="divide-y divide-gray-100">
            {list.map(p => (
              <li key={p.id} className="flex flex-col sm:flex-row sm:items-center gap-2 px-4 py-3">
                <div className="flex-1 min-w-0">
                  <p className="font-semibold flex items-center gap-2">{p.apparatus}
                    <Badge tone={p.mode === 'paper' ? 'neutral' : 'info'}>{p.mode === 'paper' ? 'Papier' : 'Tablets'}</Badge>
                  </p>
                  <p className="text-sm text-gray-600">{seatSummary(p.seats)} · {p.start_order.length} {gymnastsWord(competition)}</p>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setSheet({ kind: 'order', panel: p })}>Reihenfolge</Button>
                  {p.mode === 'devices' && <Button size="sm" variant="secondary" onClick={() => setSheet({ kind: 'pins', panels: [p] })}>PINs</Button>}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      ))}

      {sheet?.kind === 'wizard' && <SetupWizard competition={competition} entries={entries} panels={panels ?? []}
        onClose={close} onDone={() => { close(); void load(); }} />}
      {sheet?.kind === 'manual' && <ManualPanelSheet competition={competition} panels={panels ?? []} onClose={close}
        onCreated={async id => { const fresh = await wk.panels(cid); setPanels(fresh); const p = fresh.find(x => x.id === id); setSheet(p ? { kind: 'order', panel: p } : null); }} />}
      {sheet?.kind === 'order' && <StartOrderSheet competition={competition} panel={sheet.panel} entries={entries}
        onClose={close} onSaved={() => { close(); void load(); }} />}
      {sheet?.kind === 'pins' && <PinSheet competition={competition} panels={sheet.panels} onClose={close} />}
    </div>
  );
};

// ------------------------------------------------------------------ panel settings
const PanelSettings: React.FC<{ competition: WkCompetition; value: PanelSetup; onChange: (v: PanelSetup) => void }> = ({
  competition, value, onChange,
}) => {
  const eOptions = competition.gender === 'F' ? [1, 2, 4] : [1, 2, 3, 4];
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <span className="text-sm font-medium text-gray-700">Eingabe</span>
        <Segmented label="Eingabe" value={value.mode} onChange={mode => onChange({ ...value, mode })}
          options={[{ value: 'devices', label: 'Tablets/Handys' }, { value: 'paper', label: 'Papier (Rechenbüro)' }]} />
      </div>
      <div className="flex flex-col gap-1">
        <span className="text-sm font-medium text-gray-700">E-Kampfrichter pro Gerät</span>
        <Segmented label="E-Kampfrichter" value={value.eCount} onChange={eCount => onChange({ ...value, eCount, d1AlsoE: value.d1AlsoE && eCount > 1 })}
          options={eOptions.map(n => ({ value: n, label: String(n) }))} />
      </div>
      <label className="flex items-center gap-3 min-h-[44px] text-sm">
        <input type="checkbox" className="w-5 h-5" checked={value.withD2} onChange={e => onChange({ ...value, withD2: e.target.checked })} />
        Mit D2 (zweite D-Kampfrichterin, sieht die Wertung mit)
      </label>
      <label className="flex items-center gap-3 min-h-[44px] text-sm">
        <input type="checkbox" className="w-5 h-5" checked={value.d1AlsoE} disabled={value.eCount < 2}
          onChange={e => onChange({ ...value, d1AlsoE: e.target.checked })} />
        D1 gibt auch die E1-Note (spart einen Platz)
      </label>
      <p className="text-xs text-gray-500">Plätze: {seatSummary(seatsFor(value))}</p>
    </div>
  );
};

// ------------------------------------------------------------------ wizard
const SetupWizard: React.FC<{ competition: WkCompetition; entries: WkEntry[]; panels: WkPanel[]; onClose: () => void;
  onDone: () => void }> = ({ competition, entries, panels, onClose, onDone }) => {
  const toast = useToast();
  const cid = competition.id;
  const n = competition.apparatus.length;
  const byId = useMemo(() => new Map(entries.map(e => [e.id, e])), [entries]);
  const assigned = useMemo(() => new Set(panels.flatMap(p => p.start_order)), [panels]);
  const [maxSize, setMaxSize] = useState('12');
  const [onlyNew, setOnlyNew] = useState(assigned.size > 0);
  const [riegen, setRiegen] = useState<string[][] | null>(null);
  const [firstDg, setFirstDg] = useState(String(Math.max(0, ...panels.map(p => p.durchgang)) + 1));
  const [setup, setSetup] = useState<PanelSetup>({ mode: 'devices', eCount: 2, withD2: false, d1AlsoE: false });
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<string | null>(null);

  const size = Number(maxSize);
  useEffect(() => {
    if (!(size >= 1 && size <= 50)) return;
    wk.riegen(cid, size).then(list => {
      const sortRiege = (ids: string[]) => [...ids].sort((a, b) => (byId.get(a)?.start_number ?? 1e9) - (byId.get(b)?.start_number ?? 1e9));
      setRiegen(list.map(r => sortRiege(onlyNew ? r.filter(id => !assigned.has(id)) : r)).filter(r => r.length));
      setError(null);
    }).catch(err => setError(err.message));
  }, [cid, size, onlyNew, assigned, byId]);

  const chunks = useMemo(() => {
    const result: string[][][] = [];
    for (let i = 0; i < (riegen?.length ?? 0); i += n) result.push(riegen!.slice(i, i + n));
    return result;
  }, [riegen, n]);
  const start = Number(firstDg) || 1;

  const create = async () => {
    setError(null);
    try {
      let made = 0;
      for (const [k, chunk] of chunks.entries()) {
        for (const [a, apparatus] of competition.apparatus.entries()) {
          setProgress(`Durchgang ${start + k}: ${apparatus} …`);
          const { panel } = await wk.createPanel(cid, { apparatus, durchgang: start + k, seats: seatsFor(setup), mode: setup.mode });
          await wk.setStartOrder(cid, panel, rotationOrder(chunk, a, n));
          made++;
        }
      }
      toast(`${made} Kampfgerichte angelegt`);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setProgress(null);
    }
  };

  const classesOf = (riege: string[]) => [...new Set(riege.map(id => byId.get(id)?.class_code))].filter(Boolean).join(', ');

  return (
    <Sheet open wide title="Durchgang einrichten" onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose} disabled={!!progress}>Abbrechen</Button>
      <Button busy={!!progress} disabled={!chunks.length} onClick={() => void create()}>
        {chunks.length ? `${chunks.length * n} Kampfgerichte anlegen` : 'Anlegen'}
      </Button>
    </>}>
      <div className="flex flex-col gap-5">
        {error && <Alert tone="error">{error}</Alert>}
        {progress && <Alert tone="info">{progress}</Alert>}
        <section className="flex flex-col gap-3">
          <h3 className="font-semibold">1. Riegen</h3>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Höchstens pro Riege">{id => <Input id={id} value={maxSize} inputMode="numeric" onChange={e => setMaxSize(e.target.value.replace(/\D/g, ''))} />}</Field>
            <Field label="Erster Durchgang">{id => <Input id={id} value={firstDg} inputMode="numeric" onChange={e => setFirstDg(e.target.value.replace(/\D/g, ''))} />}</Field>
          </div>
          {assigned.size > 0 && (
            <label className="flex items-center gap-3 min-h-[44px] text-sm">
              <input type="checkbox" className="w-5 h-5" checked={onlyNew} onChange={e => setOnlyNew(e.target.checked)} />
              Nur {gymnastsWord(competition)}, die noch keinem Kampfgericht zugeteilt sind
            </label>
          )}
          <p className="text-sm text-gray-600">Riegen werden nach Klasse gebildet; große Klassen werden geteilt. Pro Durchgang höchstens {n} Riegen (eine pro Gerät).</p>
          {!riegen ? <Spinner /> : riegen.length === 0 ? <Alert tone="info">Alle sind schon zugeteilt.</Alert> : (
            <ol className="flex flex-col gap-3">
              {chunks.map((chunk, k) => (
                <li key={k} className="rounded-lg border border-gray-200">
                  <p className="px-3 py-2 bg-gray-50 font-semibold text-sm">Durchgang {start + k}</p>
                  <ul className="divide-y divide-gray-100">
                    {chunk.map((riege, i) => (
                      <li key={i} className="px-3 py-2 text-sm flex flex-wrap justify-between gap-2">
                        <span><strong>Riege {k * n + i + 1}</strong> · {riege.length} · {classesOf(riege)}</span>
                        <span className="text-gray-600">beginnt am {competition.apparatus[i]}</span>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ol>
          )}
        </section>
        <section className="flex flex-col gap-3">
          <h3 className="font-semibold">2. Kampfgericht pro Gerät</h3>
          <PanelSettings competition={competition} value={setup} onChange={setSetup} />
        </section>
      </div>
    </Sheet>
  );
};

const ManualPanelSheet: React.FC<{ competition: WkCompetition; panels: WkPanel[]; onClose: () => void;
  onCreated: (id: string) => Promise<void> }> = ({ competition, panels, onClose, onCreated }) => {
  const [apparatus, setApparatus] = useState(competition.apparatus[0]);
  const [dg, setDg] = useState(String(Math.max(1, ...panels.map(p => p.durchgang))));
  const [setup, setSetup] = useState<PanelSetup>({ mode: 'devices', eCount: 2, withD2: false, d1AlsoE: false });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      const { panel } = await wk.createPanel(competition.id, { apparatus, durchgang: Number(dg) || 1, seats: seatsFor(setup), mode: setup.mode });
      await onCreated(panel);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet open title="Kampfgericht anlegen" onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} onClick={() => void create()}>Anlegen und Reihenfolge festlegen</Button>
    </>}>
      <div className="flex flex-col gap-4">
        {error && <Alert tone="error">{error}</Alert>}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Gerät">{id => <Select id={id} value={apparatus} onChange={e => setApparatus(e.target.value)}>{competition.apparatus.map(a => <option key={a}>{a}</option>)}</Select>}</Field>
          <Field label="Durchgang">{id => <Input id={id} value={dg} inputMode="numeric" onChange={e => setDg(e.target.value.replace(/\D/g, ''))} />}</Field>
        </div>
        <PanelSettings competition={competition} value={setup} onChange={setSetup} />
      </div>
    </Sheet>
  );
};

// ------------------------------------------------------------------ start order
const StartOrderSheet: React.FC<{ competition: WkCompetition; panel: WkPanel; entries: WkEntry[]; onClose: () => void;
  onSaved: () => void }> = ({ competition, panel, entries, onClose, onSaved }) => {
  const toast = useToast();
  const byId = useMemo(() => new Map(entries.map(e => [e.id, e])), [entries]);
  const [order, setOrder] = useState<string[]>(panel.start_order);
  const [search, setSearch] = useState('');
  const [classCode, setClassCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inOrder = new Set(order);
  const candidates = entries.filter(e => !inOrder.has(e.id) && (!classCode || e.class_code === classCode)
    && (!search || `${fullName(e)} ${e.club} ${e.start_number ?? ''}`.toLowerCase().includes(search.toLowerCase())));

  const move = (i: number, d: number) => setOrder(o => {
    const next = [...o];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    return next;
  });
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await wk.setStartOrder(competition.id, panel.id, order);
      toast('Reihenfolge gespeichert');
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open wide title={`Reihenfolge · ${panel.apparatus} · DG ${panel.durchgang}`} onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} onClick={() => void save()}>Speichern</Button>
    </>}>
      <div className="grid md:grid-cols-2 gap-4">
        {error && <Alert tone="error" className="md:col-span-2">{error}</Alert>}
        <div>
          <h3 className="font-semibold mb-2">Startreihenfolge ({order.length})</h3>
          {order.length === 0 ? <p className="text-sm text-gray-500">Noch leer – rechts hinzufügen.</p> : (
            <ol className="flex flex-col gap-1">
              {order.map((id, i) => {
                const e = byId.get(id);
                return (
                  <li key={id} className="flex items-center gap-1 rounded-lg border border-gray-200 pl-3 pr-1 py-1">
                    <span className="w-6 text-sm text-gray-500 wk-num">{i + 1}.</span>
                    <span className="flex-1 min-w-0 text-sm"><span className="font-medium">{e ? fullName(e) : id}</span>
                      <span className="text-gray-500"> · {e?.class_code}</span></span>
                    <Button size="sm" variant="ghost" disabled={i === 0} onClick={() => move(i, -1)} aria-label="nach oben"><ArrowUp className="w-4 h-4" aria-hidden /></Button>
                    <Button size="sm" variant="ghost" disabled={i === order.length - 1} onClick={() => move(i, 1)} aria-label="nach unten"><ArrowDown className="w-4 h-4" aria-hidden /></Button>
                    <Button size="sm" variant="ghost" onClick={() => setOrder(o => o.filter(x => x !== id))} aria-label="entfernen"><X className="w-4 h-4" aria-hidden /></Button>
                  </li>
                );
              })}
            </ol>
          )}
        </div>
        <div>
          <h3 className="font-semibold mb-2">Hinzufügen</h3>
          <div className="grid grid-cols-2 gap-2 mb-2">
            <Input value={search} onChange={e => setSearch(e.target.value)} placeholder="Suchen" type="search" aria-label="Suchen" />
            <Select value={classCode} onChange={e => setClassCode(e.target.value)} aria-label="Klasse">
              <option value="">Alle Klassen</option>
              {competition.classes.map(c => <option key={c.code} value={c.code}>{c.code}</option>)}
            </Select>
          </div>
          {classCode && candidates.length > 0 && (
            <Button size="sm" variant="secondary" block className="mb-2" onClick={() => setOrder(o => [...o, ...candidates.map(e => e.id)])}>
              Alle {candidates.length} aus {classCode} hinzufügen
            </Button>
          )}
          <ul className="flex flex-col gap-1 max-h-[50vh] overflow-y-auto">
            {candidates.slice(0, 100).map(e => (
              <li key={e.id}>
                <button type="button" onClick={() => setOrder(o => [...o, e.id])}
                  className="w-full flex items-center gap-2 rounded-lg border border-dashed border-gray-300 px-3 py-2 min-h-[44px] text-left text-sm hover:bg-blue-50">
                  <Plus className="w-4 h-4 text-blue-700" aria-hidden />
                  <span className="flex-1"><span className="font-medium">{fullName(e)}</span> <span className="text-gray-500">· {e.club} · {e.class_code}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Sheet>
  );
};

// ------------------------------------------------------------------ PINs
interface IssuedPin { panel: WkPanel; seat: string; roles: string[]; pin: string }

const PinSheet: React.FC<{ competition: WkCompetition; panels: WkPanel[]; onClose: () => void }> = ({ competition, panels, onClose }) => {
  const [seat, setSeat] = useState('');
  const [issued, setIssued] = useState<IssuedPin[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const single = panels.length === 1 ? panels[0] : null;

  const issue = async () => {
    setBusy(true);
    setError(null);
    try {
      const result: IssuedPin[] = [];
      for (const panel of panels) {
        const { pins } = await wk.issuePins(competition.id, panel.id, single && seat ? seat : undefined);
        for (const [s, pin] of Object.entries(pins)) result.push({ panel, seat: s, roles: panel.seats[s], pin });
      }
      setIssued(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const title = single ? `PINs · ${single.apparatus} · DG ${single.durchgang}` : `PINs · Durchgang ${panels[0]?.durchgang}`;
  return (
    <Sheet open wide title={title} onClose={onClose} footer={issued ? <>
      <Button variant="secondary" onClick={onClose}>Schließen</Button>
      <Button icon={<Printer className="w-5 h-5" aria-hidden />} onClick={() => window.print()}>Drucken</Button>
    </> : <>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} onClick={() => void issue()}>PINs ausgeben</Button>
    </>}>
      {!issued ? (
        <div className="flex flex-col gap-4">
          {error && <Alert tone="error">{error}</Alert>}
          <p>Jeder Platz bekommt eine eigene 6-stellige PIN und einen QR-Code. Kampfrichter scannen den Code und sind sofort an ihrem Platz angemeldet.</p>
          <Alert tone="warning">Wurden schon PINs ausgegeben, werden sie ungültig. Wer damit angemeldet ist, muss sich mit der neuen PIN anmelden (so wird auch ein Platz neu besetzt).</Alert>
          {single && (
            <Field label="Für welche Plätze?">
              {id => (
                <Select id={id} value={seat} onChange={e => setSeat(e.target.value)}>
                  <option value="">Alle Plätze</option>
                  {Object.keys(single.seats).map(s => <option key={s} value={s}>nur {s} (neu besetzen)</option>)}
                </Select>
              )}
            </Field>
          )}
        </div>
      ) : (
        <div className="wk-print">
          <p className="text-sm text-gray-600 mb-3 print:hidden">Die PINs werden nur jetzt angezeigt. Bitte drucken oder abschreiben.</p>
          <ul className="grid grid-cols-1 sm:grid-cols-2 gap-3 print:grid-cols-2">
            {issued.map(p => {
              const link = absoluteLink(`/kampfrichter?wk=${encodeURIComponent(competition.id)}&pin=${p.pin}`);
              return (
                <li key={`${p.panel.id}-${p.seat}`} className="wk-page-break rounded-xl border-2 border-dashed border-gray-400 p-4 flex gap-4 items-center">
                  <QrCode value={link} size={120} label={`QR-Code für ${p.panel.apparatus} ${p.seat}`} />
                  <div className="min-w-0">
                    <p className="text-xs text-gray-500 truncate">{competition.name}</p>
                    <p className="text-xl font-bold leading-tight">{p.panel.apparatus} · {p.seat}</p>
                    <p className="text-sm text-gray-600">Durchgang {p.panel.durchgang}{p.roles.length > 1 ? ` · ${p.roles.join(' + ')}` : ''}</p>
                    <p className="mt-2 text-xs text-gray-500">PIN</p>
                    <p className="text-3xl font-mono font-bold tracking-widest wk-num">{p.pin}</p>
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="text-xs text-gray-500 mt-3">Ohne QR-Code: {absoluteLink('/kampfrichter')} öffnen, Wettkampf „{competition.name}“ wählen, PIN eingeben.</p>
        </div>
      )}
    </Sheet>
  );
};
