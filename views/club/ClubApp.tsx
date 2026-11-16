import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Building2, FileSpreadsheet, Gavel, Link2, Music, Pencil, Plus, Trash2, Trophy, Users } from 'lucide-react';
import { AppShell, type NavItem } from '../../components/AppShell';
import { useToast } from '../../components/Toast';
import { Alert, Badge, Button, ConfirmSheet, EmptyState, Field, Input, Section, Spinner, Stat } from '../../components/ui';
import { navigate, type Route } from '../../services/router';
import { wk } from '../../services/wkApi';
import { fullName, gymnastsWord, isKuer, registrationState } from '../../services/wkText';
import { EntrySheet, EntrySummary, ImportPanel, JudgeSheet, MusicSheet } from '../shared/EntryForms';
import { Results } from '../shared/Results';
import type { WkCompetition, WkEntry, WkJudge, WkMe, WkQuota } from '../../types';

type Tab = 'meldungen' | 'kampfrichter' | 'import' | 'ergebnisse';

/** #/verein?t=<token> (link from the invitation) → logged in; then #/verein/<tab>. */
export const ClubApp: React.FC<{ route: Route }> = ({ route }) => {
  const [me, setMe] = useState<WkMe | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const token = route.query.get('t');
  const hadToken = useRef(!!token);

  const loginWith = useCallback(async (value: string) => {
    setMe(undefined);
    try {
      await wk.clubLogin(value);
      setError(null);
      setMe(await wk.me());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setMe(null);
    }
  }, []);

  useEffect(() => {
    if (!hadToken.current) wk.me().then(m => setMe(m?.kind === 'club' ? m : null)).catch(() => setMe(null));
  }, []);
  useEffect(() => {
    if (!token) return;
    navigate('/verein', true);             // the token does not stay in the address bar or history
    void loginWith(token);
  }, [token, loginWith]);

  if (me === undefined) return <div className="min-h-screen bg-gray-100"><Spinner /></div>;
  if (!me) return <ClubWelcome error={error} onToken={t => void loginWith(t)} />;
  const tab = (['meldungen', 'kampfrichter', 'import', 'ergebnisse'].includes(route.path[1]) ? route.path[1] : 'meldungen') as Tab;
  return <ClubPortal me={me} tab={tab} onLogout={() => void wk.logout().finally(() => setMe(null))} />;
};

const ClubWelcome: React.FC<{ error: string | null; onToken: (token: string) => void }> = ({ error, onToken }) => {
  const [link, setLink] = useState('');
  const token = (() => {
    const match = /[?&]t=([^&\s]+)/.exec(link);
    return match ? decodeURIComponent(match[1]) : link.trim();
  })();
  return (
    <div className="min-h-screen bg-gray-100 flex flex-col">
      <header className="bg-amber-500 text-amber-950">
        <div className="max-w-md mx-auto px-4 py-3">
          <a href="#/" className="font-semibold flex items-center gap-2"><Building2 className="w-5 h-5" aria-hidden />Verein</a>
        </div>
      </header>
      <main className="flex-1 w-full max-w-md mx-auto px-4 py-8">
        <div className="bg-white rounded-2xl shadow-lg p-5 flex flex-col gap-4">
          <div className="text-center">
            <div className="bg-amber-100 text-amber-700 w-14 h-14 rounded-full flex items-center justify-center mx-auto mb-3">
              <Link2 className="w-7 h-7" aria-hidden />
            </div>
            <h1 className="text-xl font-bold">Meldung für deinen Verein</h1>
            <p className="text-sm text-gray-600 mt-1">
              Öffne den Einladungslink, den euch die Wettkampfleitung geschickt hat. Du brauchst kein Passwort.
            </p>
          </div>
          {error && <Alert tone="error">{error}</Alert>}
          <form className="flex flex-col gap-3" onSubmit={e => { e.preventDefault(); if (token.length >= 16) onToken(token); }}>
            <Field label="Oder den Link hier einfügen">
              {id => <Input id={id} value={link} onChange={e => setLink(e.target.value)} placeholder="https://…#/verein?t=…" autoComplete="off" />}
            </Field>
            <Button type="submit" size="lg" disabled={token.length < 16}
              className="bg-amber-500 text-amber-950 hover:bg-amber-600 active:bg-amber-700 disabled:bg-amber-200">
              Weiter
            </Button>
          </form>
          <p className="text-xs text-gray-500 text-center">Kein Link? Bitte bei der Wettkampfleitung melden.</p>
        </div>
      </main>
    </div>
  );
};

const ClubPortal: React.FC<{ me: WkMe; tab: Tab; onLogout: () => void }> = ({ me, tab, onLogout }) => {
  const cid = me.competition_id ?? '';
  const club = me.club ?? '';
  const [competition, setCompetition] = useState<WkCompetition | null>(null);
  const [entries, setEntries] = useState<WkEntry[] | null>(null);
  const [judges, setJudges] = useState<WkJudge[]>([]);
  const [quota, setQuota] = useState<WkQuota | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const [c, e, j, q] = await Promise.all([wk.competition(cid), wk.entries(cid), wk.judges(cid), wk.quota(cid)]);
      setCompetition(c);
      setEntries(e);
      setJudges(j);
      setQuota(q[club] ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, club]);
  useEffect(() => { void reload(); }, [reload]);

  const word = gymnastsWord(competition);
  const nav: NavItem<Tab>[] = [
    { key: 'meldungen', label: word, icon: <Users className="w-5 h-5" aria-hidden /> },
    { key: 'kampfrichter', label: 'Kampfrichter', icon: <Gavel className="w-5 h-5" aria-hidden /> },
    { key: 'import', label: 'Excel', icon: <FileSpreadsheet className="w-5 h-5" aria-hidden /> },
    { key: 'ergebnisse', label: 'Ergebnisse', icon: <Trophy className="w-5 h-5" aria-hidden /> },
  ];
  const state = competition ? registrationState(competition) : null;

  return (
    <AppShell title={club} subtitle={competition?.name} nav={nav} active={tab}
      onNavigate={key => navigate(`/verein/${key}`)} onLogout={onLogout}>
      {error && <Alert tone="error" className="mb-4">{error}</Alert>}
      {!competition || !entries ? <Spinner /> : (
        <div className="flex flex-col gap-4">
          {tab !== 'ergebnisse' && state && (
            <Alert tone={state.open ? 'info' : 'warning'} title={state.open ? 'Meldung offen' : 'Meldung geschlossen'}>
              {state.text}{!state.open && competition.registration_open && ' Änderungen nur noch über die Wettkampfleitung.'}
            </Alert>
          )}
          {tab === 'meldungen' && <ClubEntries competition={competition} club={club} entries={entries} judges={judges}
            quota={quota} canEdit={!!state?.open} reload={reload} />}
          {tab === 'kampfrichter' && <ClubJudges competition={competition} club={club} judges={judges} quota={quota}
            canEdit={!!state?.open} reload={reload} />}
          {tab === 'import' && <ImportPanel competition={competition} asClub disabled={!state?.open} onImported={() => void reload()} />}
          {tab === 'ergebnisse' && <Results competition={competition} ownClub={club}
            preferredClasses={[...new Set(entries.map(e => e.class_code))]} />}
        </div>
      )}
    </AppShell>
  );
};

const ClubEntries: React.FC<{ competition: WkCompetition; club: string; entries: WkEntry[]; judges: WkJudge[];
  quota: WkQuota | null; canEdit: boolean; reload: () => Promise<void> }> = ({
  competition, club, entries, quota, canEdit, reload,
}) => {
  const toast = useToast();
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<WkEntry | null>(null);
  const [music, setMusic] = useState<WkEntry | null>(null);
  const [withdrawing, setWithdrawing] = useState<WkEntry | null>(null);
  const [busy, setBusy] = useState(false);
  const hasBoden = competition.apparatus.includes('Boden');
  const word = gymnastsWord(competition);
  const sorted = [...entries].sort((a, b) => a.class_code.localeCompare(b.class_code) || a.last_name.localeCompare(b.last_name));

  const withdraw = async () => {
    if (!withdrawing) return;
    setBusy(true);
    try {
      await wk.withdraw(competition.id, withdrawing.id);
      toast(`${fullName(withdrawing)} abgemeldet`);
      setWithdrawing(null);
      await reload();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        <Stat label={`${word} gemeldet`} value={entries.length} />
        <Stat label="Kampfrichter" value={quota ? `${quota.registered} / ${quota.required}` : '0'}
          tone={quota ? (quota.fulfilled ? 'success' : 'warning') : undefined} />
        {hasBoden && <Stat label="Bodenmusik fehlt" value={entries.filter(e => !e.music).length}
          tone={entries.some(e => !e.music) ? 'warning' : 'success'} />}
      </div>
      {quota && !quota.fulfilled && (
        <Alert tone="warning" title="Kampfrichter fehlen">
          Für {entries.length} {word} braucht ihr {quota.required} Kampfrichter, gemeldet sind {quota.registered}.
          Ohne Kampfrichter starten eure {word} außer Konkurrenz.
        </Alert>
      )}
      <Section flush title={`Eure ${word}`} actions={canEdit && (
        <Button size="sm" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setAdding(true)}>Melden</Button>)}>
        {sorted.length === 0 ? (
          <EmptyState icon={<Users className="w-12 h-12" />} title={`Noch keine ${word} gemeldet`}>
            {canEdit ? <>Tippe auf „Melden“ oder nutze den Excel-Import für viele auf einmal.</> : null}
          </EmptyState>
        ) : (
          <ul className="divide-y divide-gray-100">
            {sorted.map(entry => (
              <li key={entry.id} className="flex flex-col sm:flex-row sm:items-center gap-2 px-4 py-3">
                <div className="flex-1 min-w-0"><EntrySummary entry={entry} apparatus={competition.apparatus} hasMusic={hasBoden} kuer={isKuer(competition, entry.class_code)} /></div>
                <div className="flex gap-2 shrink-0">
                  {hasBoden && <Button size="sm" variant="secondary" icon={<Music className="w-4 h-4" aria-hidden />} onClick={() => setMusic(entry)}>Musik</Button>}
                  {canEdit && !isKuer(competition, entry.class_code) && <Button size="sm" variant="secondary" icon={<Pencil className="w-4 h-4" aria-hidden />} onClick={() => setEditing(entry)}>Stufen</Button>}
                  {canEdit && <Button size="sm" variant="ghost" className="text-red-700 hover:bg-red-50" onClick={() => setWithdrawing(entry)}
                    aria-label={`${fullName(entry)} abmelden`}><Trash2 className="w-4 h-4" aria-hidden /></Button>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>
      {adding && <EntrySheet competition={competition} fixedClub={club} onClose={() => setAdding(false)}
        onSaved={() => { setAdding(false); void reload(); }} />}
      {editing && <EntrySheet competition={competition} entry={editing} onClose={() => setEditing(null)}
        onSaved={() => { setEditing(null); void reload(); }} />}
      {music && <MusicSheet cid={competition.id} entry={music} canUpload={canEdit} onClose={() => setMusic(null)} onSaved={() => void reload()} />}
      <ConfirmSheet open={!!withdrawing} title="Abmelden?" confirmLabel="Abmelden" danger busy={busy}
        onClose={() => setWithdrawing(null)} onConfirm={withdraw}>
        {withdrawing && <><strong>{fullName(withdrawing)}</strong> wird aus dem Wettkampf abgemeldet. Hochgeladene Musik wird gelöscht.</>}
      </ConfirmSheet>
    </>
  );
};

const ClubJudges: React.FC<{ competition: WkCompetition; club: string; judges: WkJudge[]; quota: WkQuota | null;
  canEdit: boolean; reload: () => Promise<void> }> = ({ competition, club, judges, quota, canEdit, reload }) => {
  const [adding, setAdding] = useState(false);
  return (
    <>
      {quota && (
        <Alert tone={quota.fulfilled ? 'success' : 'warning'} title={quota.fulfilled ? 'Kampfrichter-Soll erfüllt' : 'Kampfrichter fehlen'}>
          Benötigt: {quota.required} · gemeldet: {quota.registered}
        </Alert>
      )}
      <Section flush title="Eure Kampfrichter" actions={canEdit && (
        <Button size="sm" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setAdding(true)}>Melden</Button>)}>
        {judges.length === 0 ? <EmptyState icon={<Gavel className="w-12 h-12" />} title="Noch keine Kampfrichter gemeldet" /> : (
          <ul className="divide-y divide-gray-100">
            {judges.map(j => (
              <li key={j.id} className="px-4 py-3">
                <p className="font-semibold">{j.name}</p>
                <p className="text-sm text-gray-600">{j.license}</p>
                <div className="flex flex-wrap gap-1 mt-1">
                  <Badge tone="info">{j.area === 'P' ? 'P-Stufen' : 'Kür (LK)'}</Badge>
                  {j.excluded_apparatus && <Badge tone="neutral">nicht {j.excluded_apparatus}</Badge>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>
      {adding && <JudgeSheet competition={competition} fixedClub={club} onClose={() => setAdding(false)}
        onSaved={() => { setAdding(false); void reload(); }} />}
    </>
  );
};
