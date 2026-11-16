import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { FileSpreadsheet, MoreVertical, Music, Pencil, Plus, Search, ShieldCheck, Trash2, Users } from 'lucide-react';
import { useToast } from '../../components/Toast';
import {
  Alert, Button, ConfirmSheet, EmptyState, Field, Input, Section, Select, Sheet, Spinner, Textarea,
} from '../../components/ui';
import { wk } from '../../services/wkApi';
import { fullName, gymnastsWord, isKuer, issueText } from '../../services/wkText';
import { EntrySheet, EntrySummary, ImportPanel, MusicSheet } from '../shared/EntryForms';
import type { OfficeProps } from './OfficeApp';
import type { WkEntry } from '../../types';

export const Entries: React.FC<OfficeProps> = ({ role, competition }) => {
  const toast = useToast();
  const cid = competition.id;
  const organiser = role === 'organiser';
  const [entries, setEntries] = useState<WkEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [club, setClub] = useState('');
  const [classCode, setClassCode] = useState('');
  const [issuesOnly, setIssuesOnly] = useState(false);
  const [sheet, setSheet] = useState<{ kind: 'add' | 'import' } | { kind: 'levels' | 'music' | 'override' | 'withdraw' | 'menu'; entry: WkEntry } | null>(null);
  const [busy, setBusy] = useState(false);
  const hasBoden = competition.apparatus.includes('Boden');
  const word = gymnastsWord(competition);

  const load = useCallback(async () => {
    try {
      setEntries(await wk.entries(cid));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid]);
  useEffect(() => { void load(); }, [load]);

  const clubs = useMemo(() => [...new Set((entries ?? []).map(e => e.club))].sort((a, b) => a.localeCompare(b, 'de')), [entries]);
  const shown = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (entries ?? [])
      .filter(e => (!club || e.club === club) && (!classCode || e.class_code === classCode) && (!issuesOnly || e.issues.length > 0))
      .filter(e => !needle || `${fullName(e)} ${e.club} ${e.start_number ?? ''}`.toLowerCase().includes(needle))
      .sort((a, b) => (a.start_number ?? 1e9) - (b.start_number ?? 1e9) || a.class_code.localeCompare(b.class_code)
        || a.last_name.localeCompare(b.last_name));
  }, [entries, search, club, classCode, issuesOnly]);
  const withIssues = entries?.filter(e => e.issues.length).length ?? 0;

  const close = () => setSheet(null);
  const saved = () => { close(); void load(); };

  const withdraw = async (entry: WkEntry) => {
    setBusy(true);
    try {
      await wk.withdraw(cid, entry.id);
      toast(`${fullName(entry)} abgemeldet`);
      saved();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const actions = (entry: WkEntry) => [
    hasBoden && { key: 'music', label: 'Musik', icon: <Music className="w-4 h-4" aria-hidden /> },
    organiser && !isKuer(competition, entry.class_code) && { key: 'levels', label: 'Stufen', icon: <Pencil className="w-4 h-4" aria-hidden /> },
    organiser && entry.issues.length > 0 && { key: 'override', label: 'Hinweis freigeben', icon: <ShieldCheck className="w-4 h-4" aria-hidden /> },
    organiser && { key: 'withdraw', label: 'Abmelden', icon: <Trash2 className="w-4 h-4" aria-hidden />, danger: true },
  ].filter(Boolean) as { key: 'music' | 'levels' | 'override' | 'withdraw'; label: string; icon: React.ReactNode; danger?: boolean }[];

  return (
    <div className="flex flex-col gap-4">
      {error && <Alert tone="error">{error}</Alert>}
      {organiser && competition.registration_open === false && (
        <Alert tone="warning">Die Meldung ist noch nicht geöffnet. Öffne sie in der Übersicht, dann können auch Nachmeldungen erfasst werden.</Alert>
      )}
      <Section flush title={`${entries?.length ?? '…'} ${word}${withIssues ? ` · ${withIssues} mit Hinweisen` : ''}`}
        actions={organiser && <>
          <Button size="sm" variant="secondary" icon={<FileSpreadsheet className="w-4 h-4" aria-hidden />} onClick={() => setSheet({ kind: 'import' })}>Excel</Button>
          <Button size="sm" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setSheet({ kind: 'add' })}>Nachmeldung</Button>
        </>}>
        <div className="p-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4 border-b border-gray-100">
          <label className="relative sm:col-span-2 lg:col-span-1">
            <span className="sr-only">Suchen</span>
            <Search className="w-5 h-5 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden />
            <Input value={search} onChange={e => setSearch(e.target.value)} placeholder="Name, Verein, Startnummer" className="pl-10" type="search" />
          </label>
          <Select value={club} onChange={e => setClub(e.target.value)} aria-label="Verein">
            <option value="">Alle Vereine</option>
            {clubs.map(c => <option key={c} value={c}>{c}</option>)}
          </Select>
          <Select value={classCode} onChange={e => setClassCode(e.target.value)} aria-label="Klasse">
            <option value="">Alle Klassen</option>
            {competition.classes.map(c => <option key={c.code} value={c.code}>{c.code}</option>)}
          </Select>
          <label className="flex items-center gap-3 min-h-[48px] px-1 text-sm">
            <input type="checkbox" className="w-5 h-5" checked={issuesOnly} onChange={e => setIssuesOnly(e.target.checked)} />
            Nur mit Hinweisen
          </label>
        </div>
        {!entries ? <Spinner /> : shown.length === 0 ? (
          <EmptyState icon={<Users className="w-12 h-12" />} title={entries.length ? 'Keine Treffer' : `Noch keine ${word} gemeldet`} />
        ) : (
          <ul className="divide-y divide-gray-100">
            {shown.map(entry => {
              const list = actions(entry);
              return (
                <li key={entry.id} className="flex items-start gap-2 px-4 py-3">
                  <div className="flex-1 min-w-0"><EntrySummary entry={entry} apparatus={competition.apparatus} showClub hasMusic={hasBoden} kuer={isKuer(competition, entry.class_code)} /></div>
                  {list.length > 0 && (
                    <>
                      <div className="hidden md:flex gap-1 shrink-0">
                        {list.map(a => (
                          <Button key={a.key} size="sm" variant={a.danger ? 'ghost' : 'secondary'} icon={a.icon}
                            className={a.danger ? 'text-red-700 hover:bg-red-50' : ''} onClick={() => setSheet({ kind: a.key, entry })}>
                            {a.danger ? <span className="sr-only">{a.label}</span> : a.label}
                          </Button>
                        ))}
                      </div>
                      <Button size="sm" variant="ghost" className="md:hidden shrink-0" aria-label={`Aktionen für ${fullName(entry)}`}
                        onClick={() => setSheet({ kind: 'menu', entry })}>
                        <MoreVertical className="w-5 h-5" aria-hidden />
                      </Button>
                    </>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      {sheet?.kind === 'menu' && (
        <Sheet open title={fullName(sheet.entry)} onClose={close}>
          <div className="flex flex-col gap-2">
            {actions(sheet.entry).map(a => (
              <Button key={a.key} variant={a.danger ? 'danger' : 'secondary'} size="lg" block icon={a.icon}
                onClick={() => setSheet({ kind: a.key, entry: sheet.entry })}>{a.label}</Button>
            ))}
          </div>
        </Sheet>
      )}
      {sheet?.kind === 'add' && <EntrySheet competition={competition} knownClubs={clubs} onClose={close} onSaved={saved} />}
      {sheet?.kind === 'levels' && <EntrySheet competition={competition} entry={sheet.entry} onClose={close} onSaved={saved} />}
      {sheet?.kind === 'music' && <MusicSheet cid={cid} entry={sheet.entry} canUpload={organiser} onClose={close} onSaved={() => void load()} />}
      {sheet?.kind === 'override' && <OverrideSheet cid={cid} entry={sheet.entry} onClose={close} onSaved={saved} />}
      {sheet?.kind === 'import' && (
        <Sheet open wide title="Excel-Import (alle Vereine)" onClose={close} footer={<Button variant="secondary" onClick={close}>Schließen</Button>}>
          <ImportPanel competition={competition} asClub={false} onImported={() => void load()} />
        </Sheet>
      )}
      <ConfirmSheet open={sheet?.kind === 'withdraw'} title="Abmelden?" confirmLabel="Abmelden" danger busy={busy} onClose={close}
        onConfirm={() => sheet && 'entry' in sheet ? withdraw(sheet.entry) : undefined}>
        {sheet && 'entry' in sheet && <><strong>{fullName(sheet.entry)}</strong> ({sheet.entry.club}) wird abgemeldet.</>}
      </ConfirmSheet>
    </div>
  );
};

const OverrideSheet: React.FC<{ cid: string; entry: WkEntry; onClose: () => void; onSaved: () => void }> = ({ cid, entry, onClose, onSaved }) => {
  const toast = useToast();
  const [index, setIndex] = useState(0);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const issue = entry.issues[index];
  const save = async () => {
    if (!issue) return;
    setBusy(true);
    setError(null);
    try {
      await wk.override(cid, entry.id, issue.code, issue.apparatus, reason.trim());
      toast('Hinweis freigegeben');
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet open title={`Hinweis freigeben · ${fullName(entry)}`} onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} disabled={!reason.trim()} onClick={() => void save()}>Freigeben</Button>
    </>}>
      <div className="flex flex-col gap-4">
        {error && <Alert tone="error">{error}</Alert>}
        <fieldset className="flex flex-col gap-2">
          <legend className="text-sm font-medium text-gray-700 mb-1">Hinweis</legend>
          {entry.issues.map((i, k) => (
            <label key={`${i.code}-${i.apparatus}`} className="flex items-center gap-3 min-h-[48px] rounded-lg border border-gray-200 px-3">
              <input type="radio" name="issue" className="w-5 h-5" checked={k === index} onChange={() => setIndex(k)} />
              {issueText(i.code, i.apparatus)}
            </label>
          ))}
        </fieldset>
        <Field label="Begründung" hint="Wird protokolliert, z. B. „Absprache mit dem Turngau“.">
          {id => <Textarea id={id} value={reason} maxLength={500} onChange={e => setReason(e.target.value)} className="min-h-[80px]" />}
        </Field>
      </div>
    </Sheet>
  );
};
