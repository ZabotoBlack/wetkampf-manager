import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Circle, Hash, LockOpen } from 'lucide-react';
import { useToast } from '../../components/Toast';
import { Alert, Badge, Button, ConfirmSheet, Section, Segmented, Spinner, Stat, cx } from '../../components/ui';
import { wk } from '../../services/wkApi';
import { useLiveEvents } from '../../services/wkHooks';
import { fmtDate, gymnastsWord, registrationState } from '../../services/wkText';
import type { OfficeProps, SectionKey } from './OfficeApp';
import type { WkEntry, WkInvite, WkPanel, WkPanelDetail, WkQuota } from '../../types';

export const Overview: React.FC<OfficeProps> = ({ role, competition, reloadCompetition, go }) => {
  const toast = useToast();
  const cid = competition.id;
  const [entries, setEntries] = useState<WkEntry[] | null>(null);
  const [quota, setQuota] = useState<Record<string, WkQuota>>({});
  const [invites, setInvites] = useState<WkInvite[]>([]);
  const [panels, setPanels] = useState<WkPanel[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState<'open' | 'numbers' | null>(null);
  const [busy, setBusy] = useState(false);
  const organiser = role === 'organiser';

  const load = useCallback(async () => {
    try {
      const [e, q, p] = await Promise.all([wk.entries(cid), wk.quota(cid), wk.panels(cid)]);
      setEntries(e);
      setQuota(q);
      setPanels(p);
      if (organiser) setInvites(await wk.invites(cid));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, organiser]);
  useEffect(() => { void load(); }, [load]);

  const act = async (kind: 'open' | 'numbers') => {
    setBusy(true);
    try {
      if (kind === 'open') await wk.openRegistration(cid);
      else await wk.assignStartNumbers(cid);
      toast(kind === 'open' ? 'Meldung geöffnet' : 'Startnummern vergeben');
      setAsking(null);
      await Promise.all([reloadCompetition(), load()]);
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const state = registrationState(competition);
  const word = gymnastsWord(competition);
  const clubs = Object.keys(quota);
  const issues = entries?.filter(e => e.issues.length).length ?? 0;
  const numbered = !!entries?.length && entries.every(e => e.start_number !== null);
  const devicePanels = panels.filter(p => p.mode === 'devices');

  const steps: { done: boolean; title: string; text: string; section?: SectionKey; action?: React.ReactNode }[] = [
    { done: competition.registration_open, title: 'Meldung öffnen', text: state.text,
      action: organiser && !competition.registration_open && (
        <Button size="sm" icon={<LockOpen className="w-4 h-4" aria-hidden />} onClick={() => setAsking('open')}>Öffnen</Button>) },
    { done: invites.length > 0, title: 'Vereine einladen', text: `${invites.filter(i => !i.revoked).length} Einladungslinks aktiv`, section: 'vereine' },
    { done: !!entries?.length && issues === 0, title: 'Meldungen prüfen',
      text: `${entries?.length ?? 0} ${word}${issues ? `, ${issues} mit Hinweisen` : ''}`, section: 'meldungen' },
    { done: numbered, title: 'Startnummern vergeben', text: numbered ? 'Alle haben eine Startnummer' : 'Nach dem Meldeschluss',
      action: organiser && !!entries?.length && !numbered && (
        <Button size="sm" variant="secondary" icon={<Hash className="w-4 h-4" aria-hidden />} onClick={() => setAsking('numbers')}>Vergeben</Button>) },
    { done: panels.length > 0, title: 'Durchgänge und Kampfgerichte einrichten', text: `${panels.length} Kampfgerichte`, section: 'durchgaenge' },
    { done: false, title: 'PINs drucken und an die Kampfrichter geben', text: `${devicePanels.length} Kampfgerichte mit Tablets`, section: 'durchgaenge' },
    { done: false, title: 'Urkunden und Ergebnislisten drucken', text: 'Nach dem Wettkampf', section: 'drucken' },
  ];

  return (
    <div className="flex flex-col gap-4">
      {error && <Alert tone="error">{error}</Alert>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
        <Stat label="Wettkampftag" value={fmtDate(competition.date)} />
        <Stat label={word} value={entries?.length ?? '…'} />
        <Stat label="Vereine" value={clubs.length} />
        <Stat label="Kampfrichter-Soll" value={`${clubs.filter(c => quota[c].fulfilled).length} / ${clubs.length}`}
          tone={clubs.every(c => quota[c].fulfilled) ? 'success' : 'warning'} />
      </div>

      {panels.length > 0 && <StatusBoard cid={cid} panels={panels} />}

      {(organiser || role === 'head_judge') && (
        <Section title="Schritt für Schritt">
          <ol className="flex flex-col divide-y divide-gray-100 -my-2">
            {steps.map(step => (
              <li key={step.title} className="flex items-center gap-3 py-3">
                {step.done ? <CheckCircle2 className="w-6 h-6 text-green-600 shrink-0" aria-label="erledigt" />
                  : <Circle className="w-6 h-6 text-gray-300 shrink-0" aria-label="offen" />}
                <div className="flex-1 min-w-0">
                  <p className={cx('font-medium', step.done && 'text-gray-500')}>{step.title}</p>
                  <p className="text-sm text-gray-500">{step.text}</p>
                </div>
                {step.action || (step.section && (
                  <Button size="sm" variant="ghost" onClick={() => go(step.section!)}>Öffnen</Button>))}
              </li>
            ))}
          </ol>
        </Section>
      )}

      <Section title="Wettkampf">
        <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-2 text-sm">
          <div><dt className="text-gray-500">Meldung</dt><dd>{state.text}</dd></div>
          <div><dt className="text-gray-500">Geräte</dt><dd>{competition.apparatus.join(' · ')}</dd></div>
          <div><dt className="text-gray-500">Klassen</dt><dd>{competition.classes.map(c => c.code).join(', ')}</dd></div>
          <div><dt className="text-gray-500">Regelwerk</dt><dd>{competition.ruleset} · Saison {competition.season}</dd></div>
        </dl>
      </Section>

      <ConfirmSheet open={asking === 'open'} title="Meldung öffnen?" confirmLabel="Öffnen" busy={busy}
        onClose={() => setAsking(null)} onConfirm={() => act('open')}>
        Vereine können dann bis zum Meldeschluss ({state.text.replace('Meldeschluss: ', '')}) melden.
      </ConfirmSheet>
      <ConfirmSheet open={asking === 'numbers'} title="Startnummern vergeben?" confirmLabel="Vergeben" busy={busy}
        onClose={() => setAsking(null)} onConfirm={() => act('numbers')}>
        Alle {word} ohne Startnummer bekommen eine – sortiert nach Klasse und Name. Vergebene Nummern bleiben.
      </ConfirmSheet>
    </div>
  );
};

/** Live: progress and current gymnast of every panel in one Durchgang. */
const StatusBoard: React.FC<{ cid: string; panels: WkPanel[] }> = ({ cid, panels }) => {
  const durchgaenge = useMemo(() => [...new Set(panels.map(p => p.durchgang))].sort((a, b) => a - b), [panels]);
  const [dg, setDg] = useState(durchgaenge[0]);
  const [details, setDetails] = useState<WkPanelDetail[] | null>(null);
  const shown = panels.filter(p => p.durchgang === dg);

  const load = useCallback(async () => {
    setDetails(await Promise.all(panels.filter(p => p.durchgang === dg).map(p => wk.panel(cid, p.id))));
  }, [cid, dg, panels]);
  useEffect(() => { void load().catch(() => undefined); }, [load]);
  useLiveEvents(cid, 4000, events => {
    if (events.some(e => shown.some(p => p.id === e.panel))) void load().catch(() => undefined);
  });

  return (
    <Section title="Live" actions={durchgaenge.length > 1 && (
      <Segmented label="Durchgang" value={dg} onChange={setDg} className="min-w-[200px]"
        options={durchgaenge.map(n => ({ value: n, label: `DG ${n}` }))} />)}>
      {!details ? <Spinner /> : (
        <ul className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {details.map(p => {
            const done = p.queue.filter(g => g.status !== 'open').length;
            const total = p.queue.length;
            return (
              <li key={p.id} className="rounded-lg border border-gray-200 p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-semibold">{p.apparatus}</p>
                  <Badge tone={p.mode === 'paper' ? 'neutral' : 'info'}>{p.mode === 'paper' ? 'Papier' : 'Tablets'}</Badge>
                </div>
                <div className="h-2 rounded-full bg-gray-100 mt-2 overflow-hidden" role="progressbar" aria-valuemin={0}
                  aria-valuemax={total} aria-valuenow={done} aria-label={`${p.apparatus}: ${done} von ${total}`}>
                  <div className="h-full bg-green-500 transition-all" style={{ width: total ? `${(done / total) * 100}%` : '0%' }} />
                </div>
                <p className="text-sm text-gray-600 mt-1 wk-num">{done} / {total} gewertet</p>
                <p className="text-sm mt-1 truncate">
                  {p.current ? <>Jetzt: <strong>{p.current.name}</strong></> : total ? <span className="text-green-700">fertig</span> : 'keine Riege'}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </Section>
  );
};
