import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Calculator } from 'lucide-react';
import { useToast } from '../../components/Toast';
import { Alert, Badge, Button, EmptyState, Field, Input, Section, Segmented, Select, Spinner, cx } from '../../components/ui';
import { apiToPad, padToApi } from '../../components/NumberPad';
import { wk } from '../../services/wkApi';
import { useLiveEvents } from '../../services/wkHooks';
import { STATUS_LABEL, deductionError, fmt, toMilli } from '../../services/wkText';
import type { OfficeProps } from './OfficeApp';
import type { WkGymnast, WkPanel, WkPanelDetail, WkPerformance } from '../../types';

/**
 * Rechenbüro: fast keyboard entry from the paper judge sheets (start number → D, E1…E4, nA).
 * Enter jumps to the next field; Enter in the last field saves and publishes.
 */
export const PaperDesk: React.FC<OfficeProps> = ({ competition }) => {
  const cid = competition.id;
  const [panels, setPanels] = useState<WkPanel[] | null>(null);
  const [pid, setPid] = useState('');
  const [panel, setPanel] = useState<WkPanelDetail | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [number, setNumber] = useState('');
  const [error, setError] = useState<string | null>(null);
  const numberInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    wk.panels(cid).then(list => {
      const paper = list.filter(p => p.mode === 'paper');
      setPanels(paper);
      if (paper.length) setPid(paper[0].id);
    }).catch(err => setError(err.message));
  }, [cid]);

  const loadPanel = useCallback(async () => {
    if (!pid) return;
    try {
      setPanel(await wk.panel(cid, pid));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, pid]);
  useEffect(() => { setSelected(null); void loadPanel(); }, [loadPanel]);
  useLiveEvents(cid, 5000, events => { if (events.some(e => e.panel === pid)) void loadPanel(); });

  const gymnast = panel?.queue.find(g => g.entry_id === (selected ?? panel.current?.entry_id)) ?? null;

  const pickNumber = (e: React.FormEvent) => {
    e.preventDefault();
    const hit = panel?.queue.find(g => String(g.start_number) === number.trim());
    if (hit) {
      setSelected(hit.entry_id);
      setNumber('');
      setError(null);
    } else setError(`Startnummer ${number} ist nicht in dieser Riege.`);
  };

  if (!panels) return error ? <Alert tone="error">{error}</Alert> : <Spinner />;
  if (!panels.length) {
    return <Section><EmptyState icon={<Calculator className="w-12 h-12" />} title="Kein Papier-Kampfgericht">
      Die Einsatzleitung legt unter „Durchgänge“ ein Kampfgericht mit der Eingabe „Papier“ an.
    </EmptyState></Section>;
  }

  return (
    <div className="flex flex-col gap-4">
      {error && <Alert tone="error">{error}</Alert>}
      <Section>
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Kampfgericht">
            {id => (
              <Select id={id} value={pid} onChange={e => setPid(e.target.value)}>
                {panels.map(p => <option key={p.id} value={p.id}>{p.apparatus} · Durchgang {p.durchgang}</option>)}
              </Select>
            )}
          </Field>
          <form onSubmit={pickNumber}>
            <Field label="Startnummer">
              {id => <Input id={id} ref={numberInput} value={number} inputMode="numeric" placeholder="Nummer + Enter"
                onChange={e => setNumber(e.target.value.replace(/\D/g, ''))} />}
            </Field>
          </form>
        </div>
      </Section>
      {!panel ? <Spinner /> : (
        <div className="grid lg:grid-cols-[1fr_1.2fr] gap-4">
          <Section flush title="Riege" className="order-2 lg:order-1">
            <ol className="divide-y divide-gray-100 max-h-[60vh] overflow-y-auto">
              {panel.queue.map(g => (
                <li key={g.entry_id}>
                  <button type="button" onClick={() => setSelected(g.entry_id)}
                    className={cx('w-full flex items-center gap-3 px-4 py-2 min-h-[52px] text-left hover:bg-gray-50',
                      g.entry_id === gymnast?.entry_id && 'bg-blue-50')}>
                    <span className="w-8 text-center font-semibold text-gray-500 wk-num">{g.start_number ?? '–'}</span>
                    <span className="flex-1 min-w-0"><span className="block font-medium truncate">{g.name}</span>
                      <span className="block text-xs text-gray-500 truncate">{g.club} · {g.class_code}{g.level ? ` · ${g.level}` : ''}</span></span>
                    <Badge tone={g.status === 'confirmed' ? 'success' : g.status === 'not_started' ? 'warning' : 'neutral'}>{STATUS_LABEL[g.status]}</Badge>
                  </button>
                </li>
              ))}
            </ol>
          </Section>
          <div className="order-1 lg:order-2">
            {gymnast ? (
              <PaperForm key={gymnast.entry_id} cid={cid} competitionClasses={competition.classes} panel={panel} gymnast={gymnast}
                onDone={async () => { setSelected(null); await loadPanel(); numberInput.current?.focus(); }} />
            ) : <Section><EmptyState title="Alle gewertet" /></Section>}
          </div>
        </div>
      )}
    </div>
  );
};

const PaperForm: React.FC<{ cid: string; competitionClasses: OfficeProps['competition']['classes']; panel: WkPanelDetail;
  gymnast: WkGymnast; onDone: () => Promise<void> }> = ({ cid, competitionClasses, panel, gymnast, onDone }) => {
  const toast = useToast();
  const apparatus = panel.apparatus;
  const isVault = apparatus === 'Sprung';
  const isP = !!competitionClasses.find(c => c.code === gymnast.class_code)?.program.startsWith('P_');
  const eRoles = useMemo(() => {
    const all = new Set(Object.values(panel.seats).flat());
    return ['E1', 'E2', 'E3', 'E4'].filter(r => all.has(r));
  }, [panel.seats]);
  const [attempt, setAttempt] = useState(1);
  const [view, setView] = useState<WkPerformance | null>(null);
  const [d, setD] = useState('');
  const [neutral, setNeutral] = useState('');
  const [marks, setMarks] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    wk.performance(cid, gymnast.entry_id, apparatus, attempt).then(v => {
      setView(v);
      setD(v.difficulty?.d ? apiToPad(v.difficulty.d) : '');
      setNeutral(v.neutral && v.neutral !== '0.000' ? apiToPad(v.neutral) : '');
      setMarks(Object.fromEntries(Object.entries(v.marks).map(([r, m]) => [r, apiToPad(m)])));
    }).catch(err => setError(err.message));
  }, [cid, gymnast.entry_id, apparatus, attempt]);

  useEffect(() => {
    form.current?.querySelector<HTMLInputElement>('input')?.focus();
  }, [view === null, attempt]);   // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (publish: boolean) => {
    for (const role of eRoles) {
      const problem = deductionError(padToApi(marks[role] ?? ''));
      if (!marks[role] || problem) return setError(`${role}: ${marks[role] ? problem : 'fehlt'}`);
    }
    if (!isP && toMilli(padToApi(d)) === null) return setError('Die D-Note fehlt.');
    setBusy(true);
    setError(null);
    try {
      await wk.paperEntry(cid, gymnast.entry_id, apparatus, {
        e_marks: Object.fromEntries(eRoles.map(r => [r, padToApi(marks[r])])),
        d: d.trim() ? padToApi(d) : null, neutral: neutral.trim() ? padToApi(neutral) : null, attempt,
      });
      if (publish) {
        const score = await wk.confirm(cid, gymnast.entry_id, apparatus);
        toast(`${gymnast.name}: ${fmt(score.final)} freigegeben`);
        await onDone();
      } else {
        toast(`${attempt}. Sprung gespeichert`);
        setAttempt(a => (a === 1 ? 2 : a));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLFormElement>) => {
    if (e.key !== 'Enter' || !(e.target instanceof HTMLInputElement)) return;
    e.preventDefault();
    const inputs = [...(form.current?.querySelectorAll<HTMLInputElement>('input') ?? [])];
    const next = inputs[inputs.indexOf(e.target) + 1];
    if (next) next.focus();
    else void save(!isVault || attempt === 2);
  };

  return (
    <Section title={<span>{gymnast.start_number ? `#${gymnast.start_number} ` : ''}{gymnast.name}</span>}>
      <p className="text-sm text-gray-600 -mt-2 mb-3">{gymnast.club} · {gymnast.class_code}{gymnast.level ? ` · gemeldet ${gymnast.level}` : ''}</p>
      {view?.status === 'confirmed' ? (
        <Alert tone="success" title={`Freigegeben: ${fmt(view.final)}`}>Änderungen nur als Korrektur durch Einsatzleitung oder Schiedsgericht.</Alert>
      ) : (
        <form ref={form} onKeyDown={onKeyDown} onSubmit={e => { e.preventDefault(); void save(true); }} className="flex flex-col gap-4">
          {isVault && <Segmented label="Sprung" value={attempt} onChange={setAttempt}
            options={[{ value: 1, label: '1. Sprung' }, { value: 2, label: '2. Sprung' }]} />}
          {error && <Alert tone="error">{error}</Alert>}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <Field label="D-Note" hint={isP ? 'leer = gemeldete Stufe' : undefined}>
              {id => <Input id={id} value={d} inputMode="decimal" onChange={e => setD(e.target.value)} className="wk-num text-lg" />}
            </Field>
            {eRoles.map(role => (
              <Field key={role} label={`${role} Abzug`}>
                {id => <Input id={id} value={marks[role] ?? ''} inputMode="decimal" className="wk-num text-lg"
                  onChange={e => setMarks(m => ({ ...m, [role]: e.target.value }))} />}
              </Field>
            ))}
            <Field label="Neutrale Abzüge">
              {id => <Input id={id} value={neutral} inputMode="decimal" onChange={e => setNeutral(e.target.value)} className="wk-num text-lg" />}
            </Field>
          </div>
          <div className="flex flex-col sm:flex-row gap-2">
            {isVault && <Button variant="secondary" busy={busy} onClick={() => void save(false)}>{attempt}. Sprung speichern</Button>}
            <Button type="submit" variant="success" size="lg" busy={busy} className="flex-1">
              {isVault ? 'Speichern und freigeben (besserer Sprung)' : 'Speichern und freigeben'}
            </Button>
          </div>
        </form>
      )}
    </Section>
  );
};
