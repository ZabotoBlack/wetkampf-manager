import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  CheckCircle2, ChevronDown, Clock, Music, Pencil, Play, SkipForward, UserX, X,
} from 'lucide-react';
import { AppShell } from '../../components/AppShell';
import { NumberPad, apiToPad, padToApi } from '../../components/NumberPad';
import { useToast } from '../../components/Toast';
import {
  Alert, Badge, Button, ConfirmSheet, EmptyState, Input, Section, Segmented, Select, Spinner, cx,
} from '../../components/ui';
import { musicUrl, randomKey, wk, WkError } from '../../services/wkApi';
import { useLiveEvents, useWakeLock } from '../../services/wkHooks';
import { STATUS_LABEL, deductionError, fmt, fromMilli, sumMilli, toMilli } from '../../services/wkText';
import { CorrectionSheet } from '../shared/CorrectionSheet';
import type { WkCompetition, WkGymnast, WkMe, WkPanelDetail, WkPerformance } from '../../types';

const E_ROLE = /^E\d$/;
const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

export const JudgePad: React.FC<{ me: WkMe; onLogout: () => void; onSessionLost: () => void }> = ({
  me, onLogout, onSessionLost,
}) => {
  const cid = me.competition_id ?? '';
  const pid = me.panel ?? '';
  const apparatus = me.apparatus ?? '';
  const isD1 = me.roles.includes('D1');
  const eRole = me.roles.find(r => E_ROLE.test(r)) ?? null;
  const isVault = apparatus === 'Sprung';

  const [competition, setCompetition] = useState<WkCompetition | null>(null);
  const [panel, setPanel] = useState<WkPanelDetail | null>(null);
  const [view, setView] = useState<WkPerformance | null>(null);
  const [attempt, setAttempt] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [reseated, setReseated] = useState(false);
  const attemptRef = useRef(attempt);
  attemptRef.current = attempt;
  const currentId = panel?.current?.entry_id ?? null;
  const sessionLost = useRef(onSessionLost);
  sessionLost.current = onSessionLost;
  const alive = useRef(true);          // answers that arrive after a re-login must not touch the new session
  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
  }, []);
  useWakeLock(true);

  const refresh = useCallback(async () => {
    try {
      const p = await wk.panel(cid, pid);
      const v = p.current ? await wk.performance(cid, p.current.entry_id, apparatus, attemptRef.current) : null;
      if (!alive.current) return;
      setPanel(p);
      setView(v);
      setError(null);
    } catch (err) {
      if (!alive.current) return;
      if (err instanceof WkError && err.status === 401) return sessionLost.current();
      if (err instanceof WkError && err.status === 403 && /seat session/.test(String((err.body as { detail?: string })?.detail))) {
        setReseated(true);
        return;
      }
      if (!(err instanceof WkError && err.offline)) setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, pid, apparatus]);

  useEffect(() => {
    wk.competition(cid).then(setCompetition).catch(err => setError(err.message));
  }, [cid]);
  useEffect(() => { void refresh(); }, [refresh, attempt]);
  useEffect(() => { setAttempt(1); }, [currentId]);
  useEffect(() => {                    // safety net besides the live events
    const timer = setInterval(() => void refresh(), 20_000);
    return () => clearInterval(timer);
  }, [refresh]);

  const online = useLiveEvents(cid, 1500, events => {
    if (events.some(e => e.panel === pid)) void refresh();
  });

  const eRoles = useMemo(() => {
    const all = new Set(Object.values(panel?.seats ?? {}).flat());
    return ['E1', 'E2', 'E3', 'E4'].filter(r => all.has(r));
  }, [panel]);

  const seatText = `${me.seat}${me.roles.length > 1 || me.roles[0] !== me.seat ? ` (${me.roles.join(' + ')})` : ''}`;

  return (
    <AppShell title={`${apparatus} · ${seatText}`} subtitle={competition?.name ?? me.name} onLogout={onLogout} offline={!online}
      headerExtra={<span className={cx('w-3 h-3 rounded-full', online ? 'bg-green-400' : 'bg-amber-400')}
        title={online ? 'Verbunden' : 'Keine Verbindung'} aria-label={online ? 'Verbunden' : 'Keine Verbindung'} />}>
      {reseated ? (
        <Alert tone="warning" title="Dieser Platz wurde neu vergeben"
          action={<Button size="sm" onClick={onLogout}>Neu anmelden</Button>}>
          Die Einsatzleitung hat neue PINs ausgegeben. Bitte mit der neuen PIN anmelden.
        </Alert>
      ) : !panel || !competition ? (
        error ? <Alert tone="error">{error}</Alert> : <Spinner />
      ) : (
        <div className="flex flex-col gap-4">
          {error && <Alert tone="error">{error}</Alert>}
          {!panel.current ? (
            <Section>
              <EmptyState icon={<CheckCircle2 className="w-12 h-12" />}
                title={panel.queue.length ? 'Alle Übungen an diesem Gerät sind gewertet' : 'Noch keine Startreihenfolge'}>
                {panel.queue.length ? 'Danke! Die nächste Riege erscheint hier automatisch.'
                  : 'Sobald die Einsatzleitung die Riege einteilt, erscheint hier die erste Turnerin.'}
              </EmptyState>
            </Section>
          ) : (
            (() => {
              const aside = (
              <div className="flex flex-col gap-4">
                <GymnastCard gymnast={panel.current} />
                {isVault && (
                  <Segmented label="Sprung" value={attempt} onChange={setAttempt}
                    options={[{ value: 1, label: '1. Sprung' }, { value: 2, label: '2. Sprung' }]} />
                )}
                {eRole && view && (
                  <EPad key={`${panel.current.entry_id}-${attempt}`} cid={cid} entryId={panel.current.entry_id}
                    apparatus={apparatus} attempt={attempt} role={eRole} view={view} onSent={refresh} />
                )}
                {!isD1 && !eRole && view && <ReadOnlyScore view={view} eRoles={eRoles} />}
              </div>
              );
              return isD1 && view ? (
                <D1Controls key={`${panel.current.entry_id}-${attempt}`} cid={cid} competition={competition}
                  panel={panel} gymnast={panel.current} apparatus={apparatus} attempt={attempt} view={view}
                  eRoles={eRoles} refresh={refresh} aside={aside} />
              ) : aside;
            })()
          )}
          <Queue cid={cid} panel={panel} canCorrect={isD1} eRoles={eRoles} refresh={refresh} />
        </div>
      )}
    </AppShell>
  );
};

// ------------------------------------------------------------------ gymnast
const GymnastCard: React.FC<{ gymnast: WkGymnast }> = ({ gymnast }) => (
  <Section>
    <div className="flex items-center gap-4">
      <div className="shrink-0 w-16 h-16 rounded-2xl bg-blue-700 text-white flex flex-col items-center justify-center">
        <span className="text-[10px] uppercase tracking-wide opacity-80">Nr.</span>
        <span className="text-2xl font-bold leading-none wk-num">{gymnast.start_number ?? '–'}</span>
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Jetzt am Gerät</p>
        <p className="text-2xl font-bold text-gray-900 leading-tight break-words">{gymnast.name}</p>
        <p className="text-gray-600 truncate">{gymnast.club}</p>
        <div className="flex flex-wrap gap-1.5 mt-1">
          <Badge tone="info">{gymnast.class_code}</Badge>
          {gymnast.level && <Badge tone="neutral">gemeldet: {gymnast.level}</Badge>}
        </div>
      </div>
    </div>
  </Section>
);

// ------------------------------------------------------------------ E-judge pad
const EPad: React.FC<{ cid: string; entryId: string; apparatus: string; attempt: number; role: string;
  view: WkPerformance; onSent: () => Promise<void> }> = ({ cid, entryId, apparatus, attempt, role, view, onSent }) => {
  const mine = view.marks[role];
  const [value, setValue] = useState('');
  const [editing, setEditing] = useState(false);
  const [state, setState] = useState<'idle' | 'sending' | 'retrying'>('idle');
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const apiValue = padToApi(value);
  const milli = toMilli(apiValue);
  const eNote = milli !== null && milli <= 10_000 ? fmt(fromMilli(10_000 - milli), 2) : '–';

  const send = async () => {
    const problem = value === '' ? 'Bitte den Abzug eingeben.' : deductionError(apiValue);
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    setState('sending');
    const key = randomKey();                    // the same key on every retry: never counted twice
    for (let tries = 0; tries < 150; tries++) {
      try {
        await wk.submitE(cid, entryId, apparatus, apiValue, attempt, key);
        setState('idle');
        setEditing(false);
        setValue('');
        toast(`Abzug ${fmt(apiValue, 2)} gesendet`);
        await onSent();
        return;
      } catch (err) {
        if (err instanceof WkError && err.offline) {
          setState('retrying');
          await sleep(2000);
          continue;
        }
        setError(err instanceof Error ? err.message : String(err));
        setState('idle');
        return;
      }
    }
    setState('idle');
    setError('Senden fehlgeschlagen. Bitte WLAN prüfen und erneut senden.');
  };

  if (view.status !== 'open') {
    return (
      <Section>
        <div className="text-center py-6">
          <CheckCircle2 className="w-12 h-12 text-green-600 mx-auto mb-2" aria-hidden />
          <p className="text-lg font-semibold">{view.status === 'confirmed' ? 'Wertung freigegeben' : 'Nicht angetreten'}</p>
          {view.final && <p className="text-4xl font-bold mt-2 wk-num">{fmt(view.final)}</p>}
        </div>
      </Section>
    );
  }

  if (mine && !editing) {
    return (
      <Section>
        <div className="text-center py-4">
          <p className="text-sm font-semibold text-green-700 flex items-center justify-center gap-1">
            <CheckCircle2 className="w-5 h-5" aria-hidden /> Gesendet ({role})
          </p>
          <p className="text-6xl font-bold my-2 wk-num">{fmt(mine, 2)}</p>
          <p className="text-gray-600">E-Note {fmt(fromMilli(10_000 - (toMilli(mine) ?? 0)), 2)}</p>
          <p className="text-sm text-gray-500 mt-3">Warte auf die Freigabe durch D1 …</p>
          <Button variant="secondary" className="mt-4" icon={<Pencil className="w-4 h-4" aria-hidden />}
            onClick={() => { setEditing(true); setValue(apiToPad(mine)); }}>
            Abzug ändern
          </Button>
        </div>
      </Section>
    );
  }

  return (
    <Section title={`Dein Abzug (${role})`}>
      <div className="flex flex-col gap-3">
        <div className="rounded-xl bg-gray-50 border-2 border-gray-200 px-4 py-3 text-center" aria-live="polite">
          <p className="text-6xl font-bold text-gray-900 wk-num min-h-[1.2em]">{value || '0'}</p>
          <p className="text-gray-600">E-Note {eNote}</p>
        </div>
        {error && <Alert tone="error">{error}</Alert>}
        {state === 'retrying' && <Alert tone="warning">Keine Verbindung – wird automatisch erneut gesendet …</Alert>}
        <NumberPad value={value} onChange={v => { setValue(v); setError(null); }} onEnter={() => void send()}
          disabled={state !== 'idle'} />
        <div className="flex gap-2">
          {editing && <Button variant="secondary" size="lg" onClick={() => { setEditing(false); setValue(''); }}>Abbrechen</Button>}
          <Button variant="success" size="xl" block busy={state !== 'idle'} onClick={() => void send()} disabled={value === ''}>
            Abzug senden
          </Button>
        </div>
      </div>
    </Section>
  );
};

// ------------------------------------------------------------------ D2 / read-only
const ReadOnlyScore: React.FC<{ view: WkPerformance; eRoles: string[] }> = ({ view, eRoles }) => (
  <Section title="Wertung">
    <MarksList view={view} eRoles={eRoles} />
    <ScoreSummary view={view} />
    <p className="text-sm text-gray-500 mt-3">Freigeben kann nur D1.</p>
  </Section>
);

const MarksList: React.FC<{ view: WkPerformance; eRoles: string[] }> = ({ view, eRoles }) => (
  <div className="flex flex-col gap-2">
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
      {eRoles.map(role => {
        const mark = view.marks[role];
        return (
          <div key={role} className={cx('rounded-lg border px-3 py-2', mark ? 'border-green-300 bg-green-50' : 'border-gray-200 bg-gray-50')}>
            <p className="text-xs font-semibold text-gray-500">{role}</p>
            {mark ? <p className="text-2xl font-bold wk-num">{fmt(mark, 2)}</p>
              : <p className="text-gray-500 flex items-center gap-1 h-8"><Clock className="w-4 h-4" aria-hidden />wartet</p>}
          </div>
        );
      })}
    </div>
    {view.warnings.includes('E_TOLERANCE') && (
      <Alert tone="warning" title="E-Noten liegen weit auseinander">Bitte kurz mit den E-Kampfrichtern abstimmen.</Alert>
    )}
  </div>
);

const ScoreSummary: React.FC<{ view: WkPerformance }> = ({ view }) => (
  <dl className="grid grid-cols-4 gap-2 mt-3 text-center">
    {[['D', view.d], ['E', view.e], ['nA', view.neutral]].map(([label, value]) => (
      <div key={label} className="rounded-lg bg-gray-50 py-2">
        <dt className="text-xs text-gray-500">{label}</dt>
        <dd className="text-lg font-semibold wk-num">{fmt(value)}</dd>
      </div>
    ))}
    <div className="rounded-lg bg-blue-700 text-white py-2">
      <dt className="text-xs opacity-80">Endnote</dt>
      <dd className="text-lg font-bold wk-num">{fmt(view.final)}</dd>
    </div>
  </dl>
);

// ------------------------------------------------------------------ D1
const WDE_VALUES = ['0.5', '1.0', '1.5', '2.0'];
const NEUTRAL_BUTTONS = [
  { label: 'Linie', value: '0.1' }, { label: 'Linie', value: '0.3' }, { label: 'Zeit', value: '0.1' },
  { label: 'Kleidung', value: '0.3' }, { label: 'Vorstellen', value: '0.3' }, { label: 'Mattenlage', value: '0.5' },
  { label: 'Kurzübung', value: '1.0' },
];

interface Item { label: string; value: string }

/** Local list of tapped items; replaced by one "bisher" item when the server total differs (reload). */
function useSyncedItems(serverTotal: string | null | undefined): [Item[], (items: Item[]) => void] {
  const [items, setItems] = useState<Item[]>([]);
  useEffect(() => {
    const server = toMilli(serverTotal ?? '0') ?? 0;
    setItems(list => (sumMilli(list.map(i => i.value)) === server ? list
      : server ? [{ label: 'bisher', value: fromMilli(server) }] : []));
  }, [serverTotal]);
  return [items, setItems];
}

const D1Controls: React.FC<{ cid: string; competition: WkCompetition; panel: WkPanelDetail; gymnast: WkGymnast;
  apparatus: string; attempt: number; view: WkPerformance; eRoles: string[]; refresh: () => Promise<void>;
  aside: React.ReactNode }> = ({ cid, competition, panel, gymnast, apparatus, attempt, view, eRoles, refresh, aside }) => {
  const toast = useToast();
  const cls = competition.classes.find(c => c.code === gymnast.class_code);
  const isP = !!cls?.program.startsWith('P_');
  const isVault = apparatus === 'Sprung';
  const eid = gymnast.entry_id;
  const open = view.status === 'open';
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [notStarted, setNotStarted] = useState(false);

  const run = async (what: string, action: () => Promise<unknown>, done?: string) => {
    setBusy(what);
    setError(null);
    try {
      await action();
      if (done) toast(done);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  const missing = view.missing.length > 0;
  const canConfirm = open && !missing && view.d !== null;

  // Phones: one column in working order (gymnast, Ablauf, D, nA, E + Freigeben).
  // Tablets: gymnast with E-marks and Freigeben on the left, the inputs on the right.
  return (
    <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
     <div className="contents lg:flex lg:flex-col lg:gap-4">
      <div className="order-1">{aside}</div>
      <Section title="E-Noten" className="order-5">
        <MarksList view={view} eRoles={eRoles} />
        <ScoreSummary view={view} />
        {isVault && <p className="text-sm text-gray-500 mt-2">Es zählt der bessere Sprung.</p>}
        {open && (
          <div className="mt-4">
            <Button variant="success" size="xl" block disabled={!canConfirm} onClick={() => setConfirming(true)}>
              Wertung freigeben
            </Button>
            {!canConfirm && (
              <p className="text-sm text-gray-600 mt-2 text-center">
                {missing ? `Es fehlen noch: ${view.missing.join(', ')}` : 'Die D-Note fehlt noch.'}
              </p>
            )}
          </div>
        )}
      </Section>
     </div>
     <div className="contents lg:flex lg:flex-col lg:gap-4">
      {error && <div className="order-1"><Alert tone="error">{error}</Alert></div>}
      {open && (
        <Section title="Ablauf" className="order-2">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            <Button variant="primary" icon={<Play className="w-5 h-5" aria-hidden />} busy={busy === 'signal'}
              onClick={() => void run('signal', () => wk.startSignal(cid, panel.id), 'Startsignal gegeben')}>
              Startsignal
            </Button>
            <Button variant="secondary" icon={<SkipForward className="w-5 h-5" aria-hidden />} busy={busy === 'defer'}
              onClick={() => void run('defer', () => wk.defer(cid, panel.id, eid), `${gymnast.name} zurückgestellt`)}>
              Zurückstellen
            </Button>
            <Button variant="secondary" className="col-span-2 sm:col-span-1" icon={<UserX className="w-5 h-5" aria-hidden />}
              onClick={() => setNotStarted(true)}>
              Nicht angetreten
            </Button>
          </div>
          {apparatus === 'Boden' && <MusicPlayer cid={cid} entryId={eid} />}
        </Section>
      )}

      <Section title={isVault ? `D-Note · ${attempt}. Sprung` : 'D-Note'} className="order-3">
        {isP && !isVault && cls && (
          <PDifficulty levels={cls.levels[apparatus] ?? []} declared={gymnast.level} view={view} disabled={!open}
            busy={busy === 'd'} onSave={(level, wde) => run('d', () => wk.setPDifficulty(cid, eid, apparatus, level, wde, attempt))} />
        )}
        {isP && isVault && cls && (
          <VaultDifficulty codes={cls.levels.Sprung ?? []} declared={gymnast.level} view={view} vaults={competition.vaults}
            disabled={!open} busy={busy === 'd'} onSave={code => run('d', () => wk.setVault(cid, eid, code, attempt))} />
        )}
        {!isP && (
          <DirectD view={view} disabled={!open} busy={busy === 'd'}
            onSave={value => run('d', () => wk.setD(cid, eid, apparatus, value, attempt), 'D-Note gespeichert')} />
        )}
      </Section>

      <Section title="Neutrale Abzüge" className="order-4">
        <NeutralDeductions view={view} disabled={!open} busy={busy === 'n'}
          onSave={total => run('n', () => wk.setNeutral(cid, eid, apparatus, total, attempt))} />
      </Section>

     </div>

      <ConfirmSheet open={confirming} title="Wertung freigeben?" confirmLabel="Freigeben" busy={busy === 'confirm'}
        onClose={() => setConfirming(false)}
        onConfirm={() => run('confirm', async () => {
          const score = await wk.confirm(cid, eid, apparatus);
          setConfirming(false);
          toast(`${gymnast.name}: ${fmt(score.final)} freigegeben`);
        })}>
        <p className="mb-3"><strong>{gymnast.name}</strong> · {apparatus}</p>
        <ScoreSummary view={view} />
        <p className="text-sm text-gray-500 mt-3">Danach ist die Wertung öffentlich. Ändern geht nur noch als Korrektur mit Begründung.</p>
      </ConfirmSheet>
      <ConfirmSheet open={notStarted} title="Nicht angetreten?" confirmLabel="Nicht angetreten" danger
        busy={busy === 'ns'} onClose={() => setNotStarted(false)}
        onConfirm={() => run('ns', async () => {
          await wk.notStarted(cid, panel.id, eid);
          setNotStarted(false);
        }, `${gymnast.name}: nicht angetreten`)}>
        <strong>{gymnast.name}</strong> bekommt an {apparatus} keine Wertung.
      </ConfirmSheet>
    </div>
  );
};

const PDifficulty: React.FC<{ levels: string[]; declared: string | null; view: WkPerformance; disabled: boolean;
  busy: boolean; onSave: (level: string, wde: string[]) => Promise<void> }> = ({
  levels, declared, view, disabled, busy, onSave,
}) => {
  const level = view.difficulty?.level ?? declared ?? levels[0] ?? '';
  const [items, setItems] = useSyncedItems(view.difficulty?.wde);
  const [replaced, setReplaced] = useState(false);
  const save = async (nextLevel: string, next: Item[]) => {
    setItems(next);
    await onSave(nextLevel, next.map(i => i.value));
  };
  const add = (value: string) => {
    const v = replaced ? fromMilli((toMilli(value) ?? 0) + 500) : fromMilli(toMilli(value) ?? 0);
    setReplaced(false);
    void save(level, [...items, { label: replaced ? 'ersetzt' : 'fehlt', value: v }]);
  };
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-end gap-3">
        <label className="flex-1 text-sm font-medium text-gray-700">
          Geturnte Stufe
          <Select value={level} disabled={disabled || busy} className="mt-1"
            onChange={e => void save(e.target.value, items)}>
            {levels.map(l => <option key={l} value={l}>{l}{l === declared ? ' (gemeldet)' : ''}</option>)}
          </Select>
        </label>
        <div className="text-right">
          <p className="text-xs text-gray-500">D-Note</p>
          <p className="text-3xl font-bold wk-num">{fmt(view.d)}</p>
        </div>
      </div>
      <div>
        <p className="text-sm font-medium text-gray-700 mb-1">Wert des Elements (W.d.E.) abziehen</p>
        <div className="grid grid-cols-4 gap-2">
          {WDE_VALUES.map(v => (
            <Button key={v} variant="secondary" disabled={disabled || busy} onClick={() => add(v)} className="wk-num">
              −{fmt(fromMilli((toMilli(v) ?? 0) + (replaced ? 500 : 0)), 1)}
            </Button>
          ))}
        </div>
        <label className="mt-2 flex items-center gap-3 min-h-[44px] text-sm">
          <input type="checkbox" className="w-5 h-5" checked={replaced} disabled={disabled}
            onChange={e => setReplaced(e.target.checked)} />
          Element durch ein anderes ersetzt (+0,5)
        </label>
        <Chips items={items} disabled={disabled || busy} onRemove={i => void save(level, items.filter((_, k) => k !== i))} />
      </div>
    </div>
  );
};

const VaultDifficulty: React.FC<{ codes: string[]; declared: string | null; view: WkPerformance;
  vaults: Record<string, string | null>; disabled: boolean; busy: boolean; onSave: (code: string) => Promise<void> }> = ({
  codes, declared, view, vaults, disabled, busy, onSave,
}) => {
  const code = view.difficulty?.vault ?? declared ?? '';
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-end gap-3">
        <label className="flex-1 text-sm font-medium text-gray-700">
          Geturnter Sprung
          <Select value={code} disabled={disabled || busy} className="mt-1" onChange={e => void onSave(e.target.value)}>
            {codes.map(c => <option key={c} value={c}>{c}{c === declared ? ' (gemeldet)' : ''}{vaults[c] ? ` – ${fmt(vaults[c], 1)}` : ''}</option>)}
          </Select>
        </label>
        <div className="text-right">
          <p className="text-xs text-gray-500">D-Note</p>
          <p className="text-3xl font-bold wk-num">{fmt(view.d)}</p>
        </div>
      </div>
      {code && vaults[code] === null && (
        <Alert tone="warning">Der D-Wert für {code} ist noch nicht festgelegt (Turngau-Regel offen). Freigeben geht erst, wenn er feststeht.</Alert>
      )}
    </div>
  );
};

const DirectD: React.FC<{ view: WkPerformance; disabled: boolean; busy: boolean; onSave: (v: string) => Promise<void> }> = ({
  view, disabled, busy, onSave,
}) => {
  const [value, setValue] = useState(apiToPad(view.difficulty?.d ?? view.d));
  const valid = toMilli(value) !== null;
  return (
    <form className="flex items-end gap-2" onSubmit={e => { e.preventDefault(); if (valid) void onSave(padToApi(value)); }}>
      <label className="flex-1 text-sm font-medium text-gray-700">
        D-Note (Schwierigkeit)
        <Input value={value} inputMode="decimal" placeholder="z. B. 3,4" disabled={disabled} className="mt-1 text-2xl wk-num"
          onChange={e => setValue(e.target.value.replace('.', ','))} />
      </label>
      <Button type="submit" busy={busy} disabled={disabled || !valid}>Übernehmen</Button>
    </form>
  );
};

const NeutralDeductions: React.FC<{ view: WkPerformance; disabled: boolean; busy: boolean;
  onSave: (total: string) => Promise<void> }> = ({ view, disabled, busy, onSave }) => {
  const [items, setItems] = useSyncedItems(view.neutral);
  const save = async (next: Item[]) => {
    setItems(next);
    await onSave(fromMilli(sumMilli(next.map(i => i.value))));
  };
  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {NEUTRAL_BUTTONS.map(b => (
          <Button key={`${b.label}-${b.value}`} variant="secondary" size="sm" disabled={disabled || busy}
            onClick={() => void save([...items, b])} className="min-h-[48px] flex-col gap-0 leading-tight">
            <span className="text-xs font-normal text-gray-600">{b.label}</span>
            <span className="wk-num">−{fmt(b.value, 1)}</span>
          </Button>
        ))}
      </div>
      <Chips items={items} disabled={disabled || busy} onRemove={i => void save(items.filter((_, k) => k !== i))} />
      <p className="text-sm text-gray-700">Summe: <strong className="wk-num">{fmt(view.neutral)}</strong></p>
    </div>
  );
};

const Chips: React.FC<{ items: Item[]; disabled: boolean; onRemove: (index: number) => void }> = ({ items, disabled, onRemove }) =>
  items.length ? (
    <ul className="flex flex-wrap gap-2 mt-2">
      {items.map((item, i) => (
        <li key={`${i}-${item.value}`}>
          <button type="button" disabled={disabled} onClick={() => onRemove(i)}
            className="inline-flex items-center gap-1 rounded-full bg-amber-100 text-amber-900 pl-3 pr-2 min-h-[36px] text-sm font-medium disabled:opacity-50"
            aria-label={`${item.label} ${fmt(item.value, 1)} entfernen`}>
            {item.label} −{fmt(item.value, 1)} <X className="w-4 h-4" aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  ) : null;

const MusicPlayer: React.FC<{ cid: string; entryId: string }> = ({ cid, entryId }) => {
  const [failed, setFailed] = useState(false);
  return (
    <div className="mt-3 flex items-center gap-2 rounded-lg bg-gray-50 border border-gray-200 p-2">
      <Music className="w-5 h-5 text-gray-500 shrink-0" aria-hidden />
      {failed ? <span className="text-sm text-gray-600">Keine Musik hochgeladen.</span> : (
        <audio controls preload="none" src={musicUrl(cid, entryId)} onError={() => setFailed(true)} className="w-full h-10">
          <track kind="captions" />
        </audio>
      )}
    </div>
  );
};

// ------------------------------------------------------------------ queue
const Queue: React.FC<{ cid: string; panel: WkPanelDetail; canCorrect: boolean; eRoles: string[];
  refresh: () => Promise<void> }> = ({ cid, panel, canCorrect, eRoles, refresh }) => {
  const [expanded, setExpanded] = useState(false);
  const [correcting, setCorrecting] = useState<WkGymnast | null>(null);
  const done = panel.queue.filter(g => g.status !== 'open').length;
  if (!panel.queue.length) return null;
  return (
    <Section flush title={
      <button type="button" onClick={() => setExpanded(e => !e)} aria-expanded={expanded}
        className="flex items-center gap-2 w-full text-left min-h-[40px]">
        Startreihenfolge <span className="text-sm font-normal text-gray-500">{done} von {panel.queue.length} fertig</span>
        <ChevronDown className={cx('w-5 h-5 transition-transform', expanded && 'rotate-180')} aria-hidden />
      </button>}>
      {expanded && (
        <ol className="divide-y divide-gray-100">
          {panel.queue.map(g => (
            <li key={g.entry_id} className={cx('flex items-center gap-3 px-4 py-2 min-h-[56px]',
              g.entry_id === panel.current?.entry_id && 'bg-blue-50')}>
              <span className="w-8 text-center font-semibold text-gray-500 wk-num">{g.start_number ?? '–'}</span>
              <div className="flex-1 min-w-0">
                <p className="font-medium truncate">{g.name}</p>
                <p className="text-xs text-gray-500 truncate">{g.club} · {g.class_code}{g.level ? ` · ${g.level}` : ''}</p>
              </div>
              <Badge tone={g.status === 'confirmed' ? 'success' : g.status === 'not_started' ? 'warning' : 'neutral'}>
                {g.entry_id === panel.current?.entry_id ? 'jetzt' : STATUS_LABEL[g.status]}
              </Badge>
              {canCorrect && g.status === 'confirmed' && (
                <Button size="sm" variant="ghost" onClick={() => setCorrecting(g)} aria-label={`${g.name} korrigieren`}>
                  <Pencil className="w-4 h-4" aria-hidden />
                </Button>
              )}
            </li>
          ))}
        </ol>
      )}
      {correcting && (
        <CorrectionSheet cid={cid} entryId={correcting.entry_id} name={correcting.name} apparatus={panel.apparatus}
          eRoles={eRoles} onClose={() => setCorrecting(null)} onDone={() => { setCorrecting(null); void refresh(); }} />
      )}
    </Section>
  );
};
