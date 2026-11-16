import React, { useCallback, useEffect, useState } from 'react';
import {
  Building2, Calculator, CalendarDays, ChevronRight, ClipboardCheck, LayoutDashboard, ListOrdered, Pencil, Plus,
  Printer, Trophy, UserPlus, Users,
} from 'lucide-react';
import { AppShell, type NavItem } from '../../components/AppShell';
import { useToast } from '../../components/Toast';
import {
  Alert, Button, EmptyState, Field, Input, Section, Segmented, Select, Sheet, Spinner, Textarea,
} from '../../components/ui';
import { navigate, type Route } from '../../services/router';
import { wk } from '../../services/wkApi';
import { ROLE_LABEL, fmtDateTime, localToIso } from '../../services/wkText';
import { Overview } from './Overview';
import { Entries } from './Entries';
import { Clubs } from './Clubs';
import { Panels } from './Panels';
import { PaperDesk } from './PaperDesk';
import { Corrections } from './Corrections';
import { Printing } from './Printing';
import { Results } from '../shared/Results';
import { PrintView } from './PrintDocs';
import type { StaffRole, WkCompetition, WkCompetitionListItem, WkMe, WkTemplate } from '../../types';

export type SectionKey = 'uebersicht' | 'meldungen' | 'vereine' | 'durchgaenge' | 'rechenbuero' | 'korrekturen'
  | 'ergebnisse' | 'drucken';

const ALL: StaffRole[] = ['organiser', 'head_judge', 'appeals', 'secretary'];
const SECTIONS: (NavItem<SectionKey> & { roles: StaffRole[] })[] = [
  { key: 'uebersicht', label: 'Übersicht', icon: <LayoutDashboard className="w-5 h-5" aria-hidden />, roles: ALL },
  { key: 'meldungen', label: 'Meldungen', icon: <Users className="w-5 h-5" aria-hidden />, roles: ALL },
  { key: 'vereine', label: 'Vereine', icon: <Building2 className="w-5 h-5" aria-hidden />, roles: ['organiser'] },
  { key: 'durchgaenge', label: 'Durchgänge', icon: <ListOrdered className="w-5 h-5" aria-hidden />, roles: ['organiser', 'head_judge'] },
  { key: 'rechenbuero', label: 'Rechenbüro', icon: <Calculator className="w-5 h-5" aria-hidden />, roles: ['secretary'] },
  { key: 'korrekturen', label: 'Korrekturen', icon: <Pencil className="w-5 h-5" aria-hidden />, roles: ['head_judge', 'appeals'] },
  { key: 'ergebnisse', label: 'Ergebnisse', icon: <Trophy className="w-5 h-5" aria-hidden />, roles: ALL },
  { key: 'drucken', label: 'Drucken', icon: <Printer className="w-5 h-5" aria-hidden />, roles: ALL },
];

export const sectionsFor = (role: StaffRole) => SECTIONS.filter(s => s.roles.includes(role));

export interface OfficeProps {
  me: WkMe;
  role: StaffRole;
  competition: WkCompetition;
  reloadCompetition: () => Promise<void>;
  go: (section: SectionKey) => void;
}

/** #/buero → login → competitions → #/buero/<competition>/<section>. */
export const OfficeApp: React.FC<{ route: Route }> = ({ route }) => {
  const [me, setMe] = useState<WkMe | null | undefined>(undefined);
  useEffect(() => { wk.me().then(setMe).catch(() => setMe(null)); }, []);
  const logout = () => void wk.logout().finally(() => setMe(null));

  if (me === undefined) return <div className="min-h-screen bg-gray-100"><Spinner /></div>;
  if (!me || me.kind !== 'staff') return <StaffLogin other={me} onLoggedIn={setMe} />;
  const cid = route.path[1];
  if (!cid) return <CompetitionList me={me} onLogout={logout} />;
  if (route.path[2] === 'druck') return <PrintView cid={cid} doc={route.path[3]} query={route.query} />;
  return <CompetitionOffice key={cid} me={me} cid={cid} section={route.path[2] as SectionKey | undefined} onLogout={logout} />;
};

const StaffLogin: React.FC<{ other: WkMe | null; onLoggedIn: (me: WkMe) => void }> = ({ other, onLoggedIn }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await wk.staffLogin(username, password);
      const me = await wk.me();
      if (me) onLoggedIn(me);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="min-h-screen bg-gray-100 flex flex-col">
      <header className="bg-blue-700 text-white">
        <div className="max-w-md mx-auto px-4 py-3">
          <a href="#/" className="font-semibold flex items-center gap-2"><ClipboardCheck className="w-5 h-5" aria-hidden />Wettkampfbüro</a>
        </div>
      </header>
      <main className="flex-1 w-full max-w-md mx-auto px-4 py-8">
        <form onSubmit={submit} className="bg-white rounded-2xl shadow-lg p-5 flex flex-col gap-4">
          <h1 className="text-xl font-bold text-center">Anmelden</h1>
          {other && <Alert tone="info">Du bist gerade als {other.kind === 'club' ? `Verein ${other.club}` : other.name} angemeldet. Die Anmeldung hier beendet das.</Alert>}
          {error && <Alert tone="error">{error}</Alert>}
          <Field label="Benutzername">{id => <Input id={id} value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none" autoFocus />}</Field>
          <Field label="Passwort">{id => <Input id={id} type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" />}</Field>
          <Button type="submit" size="lg" busy={busy} disabled={!username || !password}>Anmelden</Button>
          <p className="text-xs text-gray-500 text-center">Konten legt die Wettkampfleitung an.</p>
        </form>
      </main>
    </div>
  );
};

const CompetitionList: React.FC<{ me: WkMe; onLogout: () => void }> = ({ me, onLogout }) => {
  const role = me.role as StaffRole;
  const [list, setList] = useState<WkCompetitionListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [accounts, setAccounts] = useState(false);
  useEffect(() => { wk.competitions().then(setList).catch(err => setError(err.message)); }, []);

  return (
    <AppShell title="Wettkampfbüro" subtitle={`${me.name} · ${ROLE_LABEL[role]}`} onLogout={onLogout}>
      <div className="flex flex-col gap-4">
        {error && <Alert tone="error">{error}</Alert>}
        <Section flush title="Wettkämpfe" actions={role === 'organiser' && <>
          <Button size="sm" variant="secondary" icon={<UserPlus className="w-4 h-4" aria-hidden />} onClick={() => setAccounts(true)}>Konten</Button>
          <Button size="sm" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setCreating(true)}>Neuer Wettkampf</Button>
        </>}>
          {!list ? <Spinner /> : list.length === 0 ? (
            <EmptyState icon={<CalendarDays className="w-12 h-12" />} title="Noch kein Wettkampf angelegt">
              {role === 'organiser' ? 'Lege einen Wettkampf an – am einfachsten aus der Vorlage.' : 'Die Wettkampfleitung legt den Wettkampf an.'}
            </EmptyState>
          ) : (
            <ul className="divide-y divide-gray-100">
              {list.map(c => (
                <li key={c.id}>
                  <a href={`#/buero/${encodeURIComponent(c.id)}`} className="flex items-center gap-3 px-4 py-3 min-h-[64px] hover:bg-gray-50 focus:outline-none focus-visible:bg-blue-50">
                    <div className="flex-1 min-w-0">
                      <p className="font-semibold truncate">{c.name}</p>
                      <p className="text-sm text-gray-500">Meldeschluss {fmtDateTime(c.registration_deadline)}</p>
                    </div>
                    <ChevronRight className="w-5 h-5 text-gray-400" aria-hidden />
                  </a>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
      {creating && <CreateCompetitionSheet onClose={() => setCreating(false)} />}
      {accounts && <StaffAccountSheet onClose={() => setAccounts(false)} />}
    </AppShell>
  );
};

const slug = (text: string) => text.toLowerCase()
  .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss')
  .normalize('NFKD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z0-9]+/g, '-').replace(/^-/, '').replace(/-$/, '').slice(0, 64);   // runs are already single dashes

function defaultDeadline(date: string): string {
  const d = date ? new Date(`${date}T23:59:00`) : new Date(Date.now() + 28 * 864e5);
  d.setDate(d.getDate() - 14);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T23:59`;
}

const CreateCompetitionSheet: React.FC<{ onClose: () => void }> = ({ onClose }) => {
  const toast = useToast();
  const [templates, setTemplates] = useState<WkTemplate[] | null>(null);
  const [source, setSource] = useState<'template' | 'file'>('template');
  const [templateKey, setTemplateKey] = useState('');
  const [yaml, setYaml] = useState('');
  const [name, setName] = useState('');
  const [id, setId] = useState('');
  const [idEdited, setIdEdited] = useState(false);
  const [date, setDate] = useState('');
  const [deadline, setDeadline] = useState(defaultDeadline(''));
  const [showYaml, setShowYaml] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const applyTemplate = useCallback((t: WkTemplate) => {
    setTemplateKey(t.key);
    setYaml(t.config_yaml);
    setName(t.name);
    setDate(t.date ?? '');
    setDeadline(defaultDeadline(t.date ?? ''));
    setId(t.id);
    setIdEdited(false);
  }, []);

  useEffect(() => {
    wk.templates().then(list => {
      setTemplates(list);
      if (list.length) applyTemplate(list[0]);
      else setSource('file');
    }).catch(err => setError(err.message));
  }, [applyTemplate]);

  const readFile = async (file: File | undefined) => {
    if (!file) return;
    const text = await file.text();
    setYaml(text);
    const nameMatch = /^[ \t]+name:[ \t]*(\S.*)$/m.exec(text);
    const idMatch = /^[ \t]+id:[ \t]*([a-z0-9-]+)/m.exec(text);
    const dateMatch = /^[ \t]+date:[ \t]*(\d{4}-\d{2}-\d{2})/m.exec(text);
    if (nameMatch) setName(nameMatch[1].trim());
    if (idMatch) { setId(idMatch[1]); setIdEdited(false); }
    if (dateMatch) { setDate(dateMatch[1]); setDeadline(defaultDeadline(dateMatch[1])); }
  };

  const idValid = /^[a-z0-9][a-z0-9-]{2,63}$/.test(id);
  const ready = !!yaml && !!name.trim() && idValid && !!deadline;

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      const created = await wk.createCompetition({ config_yaml: yaml, registration_deadline: localToIso(deadline),
        id, name: name.trim(), ...(date ? { date } : {}) });
      toast(`${created.name} angelegt`);
      navigate(`/buero/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open wide title="Neuer Wettkampf" onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} disabled={!ready} onClick={() => void create()}>Wettkampf anlegen</Button>
    </>}>
      <div className="flex flex-col gap-4">
        {error && <Alert tone="error">{error}</Alert>}
        <Segmented label="Grundlage" value={source} onChange={setSource}
          options={[{ value: 'template', label: 'Aus Vorlage' }, { value: 'file', label: 'Ausschreibung (YAML-Datei)' }]} />
        {source === 'template' ? (
          !templates ? <Spinner /> : (
            <Field label="Vorlage" hint="Klassen, Geräte, Stufen und Sprünge kommen aus der Vorlage.">
              {fid => (
                <Select id={fid} value={templateKey} onChange={e => { const t = templates.find(x => x.key === e.target.value); if (t) applyTemplate(t); }}>
                  {templates.map(t => <option key={t.key} value={t.key}>{t.name}</option>)}
                </Select>
              )}
            </Field>
          )
        ) : (
          <Field label="YAML-Datei mit Klassen, Geräten und Stufen">
            {fid => <input id={fid} type="file" accept=".yaml,.yml,text/yaml" onChange={e => void readFile(e.target.files?.[0])}
              className="block w-full text-sm file:mr-3 file:min-h-[44px] file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:font-semibold file:text-blue-800" />}
          </Field>
        )}
        <Field label="Name">{fid => <Input id={fid} value={name} onChange={e => { setName(e.target.value); if (!idEdited) setId(slug(e.target.value)); }} />}</Field>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Kennung" hint="Für Links und PIN-Login, z. B. lkm-augsburg-2027" error={id && !idValid ? '3–64 Zeichen: a–z, 0–9 und „-“' : null}>
            {fid => <Input id={fid} value={id} onChange={e => { setId(slug(e.target.value)); setIdEdited(true); }} autoCapitalize="none" />}
          </Field>
          <Field label="Wettkampftag">{fid => <Input id={fid} type="date" value={date} onChange={e => setDate(e.target.value)} />}</Field>
        </div>
        <Field label="Meldeschluss" hint="Danach können Vereine nichts mehr ändern; die Wettkampfleitung schon.">
          {fid => <Input id={fid} type="datetime-local" value={deadline} onChange={e => setDeadline(e.target.value)} />}
        </Field>
        {yaml && (
          <div>
            <Button variant="ghost" size="sm" onClick={() => setShowYaml(s => !s)}>{showYaml ? 'YAML ausblenden' : 'YAML ansehen / anpassen'}</Button>
            {showYaml && <Textarea value={yaml} onChange={e => setYaml(e.target.value)} className="mt-2 font-mono text-xs min-h-[240px]" spellCheck={false} />}
          </div>
        )}
      </div>
    </Sheet>
  );
};

const StaffAccountSheet: React.FC<{ onClose: () => void }> = ({ onClose }) => {
  const toast = useToast();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<StaffRole>('head_judge');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const valid = /^[A-Za-z0-9_.-]{3,64}$/.test(username) && password.length >= 12;
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await wk.createStaff(username, password, role);
      toast(`Konto ${username} (${ROLE_LABEL[role]}) angelegt`);
      setUsername('');
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet open title="Konto anlegen" onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Schließen</Button>
      <Button busy={busy} disabled={!valid} onClick={() => void save()}>Anlegen</Button>
    </>}>
      <form className="flex flex-col gap-4" onSubmit={e => { e.preventDefault(); if (valid) void save(); }}>
        {error && <Alert tone="error">{error}</Alert>}
        <Field label="Rolle">
          {fid => (
            <Select id={fid} value={role} onChange={e => setRole(e.target.value as StaffRole)}>
              {ALL.map(r => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
            </Select>
          )}
        </Field>
        <Field label="Benutzername" hint="3–64 Zeichen: Buchstaben, Ziffern, . _ -">
          {fid => <Input id={fid} value={username} onChange={e => setUsername(e.target.value)} autoCapitalize="none" autoComplete="off" />}
        </Field>
        <Field label="Passwort" hint="Mindestens 12 Zeichen. Bitte persönlich übergeben.">
          {fid => <Input id={fid} type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="new-password" />}
        </Field>
        <p className="text-sm text-gray-500">Kampfrichter brauchen kein Konto – sie melden sich mit der Platz-PIN an.</p>
        <button type="submit" hidden aria-hidden tabIndex={-1} />
      </form>
    </Sheet>
  );
};

const CompetitionOffice: React.FC<{ me: WkMe; cid: string; section?: SectionKey; onLogout: () => void }> = ({
  me, cid, section, onLogout,
}) => {
  const role = me.role as StaffRole;
  const [competition, setCompetition] = useState<WkCompetition | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reloadCompetition = useCallback(async () => {
    try {
      setCompetition(await wk.competition(cid));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid]);
  useEffect(() => { void reloadCompetition(); }, [reloadCompetition]);

  const nav = sectionsFor(role);
  const active = nav.some(s => s.key === section) ? section! : 'uebersicht';
  const go = (key: SectionKey) => navigate(`/buero/${encodeURIComponent(cid)}/${key}`);
  const props = competition ? { me, role, competition, reloadCompetition, go } : null;

  return (
    <AppShell title={competition?.name ?? 'Wettkampf'} subtitle={`${me.name} · ${ROLE_LABEL[role]}`} nav={nav}
      active={active} onNavigate={go} onLogout={onLogout}
      headerExtra={<a href="#/buero" className="hidden sm:inline text-sm text-blue-100 hover:text-white px-2">Alle Wettkämpfe</a>}>
      {error && <Alert tone="error" className="mb-4">{error}</Alert>}
      {!props ? (!error && <Spinner />) : (
        <>
          {active === 'uebersicht' && <Overview {...props} />}
          {active === 'meldungen' && <Entries {...props} />}
          {active === 'vereine' && <Clubs {...props} />}
          {active === 'durchgaenge' && <Panels {...props} />}
          {active === 'rechenbuero' && <PaperDesk {...props} />}
          {active === 'korrekturen' && <Corrections {...props} />}
          {active === 'ergebnisse' && <Results competition={props.competition} />}
          {active === 'drucken' && <Printing {...props} />}
        </>
      )}
    </AppShell>
  );
};
