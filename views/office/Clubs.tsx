import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Building2, Copy, Gavel, Link2, Mail, Plus } from 'lucide-react';
import { QrCode } from '../../components/QrCode';
import { useToast } from '../../components/Toast';
import { Alert, Badge, Button, ConfirmSheet, EmptyState, Input, Section, Sheet, Spinner } from '../../components/ui';
import { absoluteLink } from '../../services/router';
import { wk } from '../../services/wkApi';
import { fmtDateTime, gymnastsWord } from '../../services/wkText';
import { JudgeSheet } from '../shared/EntryForms';
import type { OfficeProps } from './OfficeApp';
import type { WkEntry, WkInvite, WkJudge, WkQuota } from '../../types';

export const Clubs: React.FC<OfficeProps> = ({ competition }) => {
  const toast = useToast();
  const cid = competition.id;
  const [invites, setInvites] = useState<WkInvite[] | null>(null);
  const [quota, setQuota] = useState<Record<string, WkQuota>>({});
  const [judges, setJudges] = useState<WkJudge[]>([]);
  const [entries, setEntries] = useState<WkEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [club, setClub] = useState('');
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<{ club: string; token: string } | null>(null);
  const [revoking, setRevoking] = useState<string | null>(null);
  const [addingJudge, setAddingJudge] = useState(false);

  const load = useCallback(async () => {
    try {
      const [i, q, j, e] = await Promise.all([wk.invites(cid), wk.quota(cid), wk.judges(cid), wk.entries(cid)]);
      setInvites(i);
      setQuota(q);
      setJudges(j);
      setEntries(e);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid]);
  useEffect(() => { void load(); }, [load]);

  const clubs = useMemo(() => [...new Set([...(invites ?? []).map(i => i.club), ...Object.keys(quota)])].sort((a, b) => a.localeCompare(b, 'de')), [invites, quota]);

  const invite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!club.trim()) return;
    setBusy(true);
    try {
      setCreated(await wk.invite(cid, club.trim()));
      setClub('');
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const revoke = async () => {
    if (!revoking) return;
    setBusy(true);
    try {
      await wk.revokeInvite(cid, revoking);
      toast(`Links von ${revoking} zurückgezogen`);
      setRevoking(null);
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const word = gymnastsWord(competition);
  const counts = entries.reduce<Record<string, number>>((m, e) => ({ ...m, [e.club]: (m[e.club] ?? 0) + 1 }), {});

  return (
    <div className="flex flex-col gap-4">
      {error && <Alert tone="error">{error}</Alert>}
      <Section title="Verein einladen">
        <form onSubmit={invite} className="flex flex-col sm:flex-row gap-2">
          <label className="flex-1">
            <span className="sr-only">Vereinsname</span>
            <Input value={club} onChange={e => setClub(e.target.value)} placeholder="Vereinsname, z. B. TSV Meitingen" list="wk-known-clubs" autoComplete="off" />
            <datalist id="wk-known-clubs">{clubs.map(c => <option key={c} value={c} />)}</datalist>
          </label>
          <Button type="submit" busy={busy} disabled={!club.trim()} icon={<Link2 className="w-5 h-5" aria-hidden />}>Einladungslink erstellen</Button>
        </form>
        <p className="text-sm text-gray-500 mt-2">Der Verein meldet über den Link – ohne Passwort. Der Vereinsname muss genau so geschrieben sein wie in den Meldungen.</p>
      </Section>

      <Section flush title="Vereine">
        {!invites ? <Spinner /> : clubs.length === 0 ? (
          <EmptyState icon={<Building2 className="w-12 h-12" />} title="Noch kein Verein eingeladen" />
        ) : (
          <ul className="divide-y divide-gray-100">
            {clubs.map(name => {
              const own = invites.filter(i => i.club === name);
              const active = own.filter(i => !i.revoked);
              const q = quota[name];
              return (
                <li key={name} className="flex flex-col sm:flex-row sm:items-center gap-2 px-4 py-3">
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold">{name}</p>
                    <p className="text-sm text-gray-600">
                      {counts[name] ?? 0} {word} · {active.length ? `Link seit ${fmtDateTime(active[0].created_at)}` : own.length ? 'Link zurückgezogen' : 'kein Link'}
                    </p>
                    <div className="flex flex-wrap gap-1 mt-1">
                      {q && <Badge tone={q.fulfilled ? 'success' : 'warning'}><Gavel className="w-3 h-3" aria-hidden />Kampfrichter {q.registered} / {q.required}</Badge>}
                    </div>
                  </div>
                  {active.length > 0 && (
                    <Button size="sm" variant="ghost" className="text-red-700 hover:bg-red-50 self-start sm:self-center" onClick={() => setRevoking(name)}>
                      Link zurückziehen
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section flush title={`Kampfrichter (${judges.length})`} actions={
        <Button size="sm" variant="secondary" icon={<Plus className="w-4 h-4" aria-hidden />} onClick={() => setAddingJudge(true)}>Nachmelden</Button>}>
        {judges.length === 0 ? <EmptyState icon={<Gavel className="w-12 h-12" />} title="Noch keine Kampfrichter gemeldet" /> : (
          <ul className="divide-y divide-gray-100">
            {judges.map(j => (
              <li key={j.id} className="px-4 py-2">
                <p className="font-medium">{j.name} <span className="text-gray-500 font-normal">· {j.club}</span></p>
                <p className="text-sm text-gray-600">{j.area === 'P' ? 'P-Stufen' : 'Kür (LK)'} · {j.license}{j.excluded_apparatus ? ` · nicht ${j.excluded_apparatus}` : ''}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {created && <InviteSheet competitionName={competition.name} word={word} invite={created} onClose={() => setCreated(null)} />}
      {addingJudge && <JudgeSheet competition={competition} knownClubs={clubs} onClose={() => setAddingJudge(false)}
        onSaved={() => { setAddingJudge(false); void load(); }} />}
      <ConfirmSheet open={!!revoking} title="Link zurückziehen?" confirmLabel="Zurückziehen" danger busy={busy}
        onClose={() => setRevoking(null)} onConfirm={revoke}>
        Alle Einladungslinks von <strong>{revoking}</strong> werden ungültig, und wer gerade damit angemeldet ist, wird abgemeldet.
        Die Meldungen bleiben erhalten. Bei Bedarf einfach einen neuen Link erstellen.
      </ConfirmSheet>
    </div>
  );
};

const InviteSheet: React.FC<{ competitionName: string; word: string; invite: { club: string; token: string };
  onClose: () => void }> = ({ competitionName, word, invite, onClose,
}) => {
  const toast = useToast();
  const link = absoluteLink(`/verein?t=${encodeURIComponent(invite.token)}`);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      toast('Link kopiert');
    } catch {
      toast('Kopieren geht hier nicht – bitte den Link markieren und kopieren.', 'error');
    }
  };
  const mail = `mailto:?subject=${encodeURIComponent(`Meldung ${competitionName}`)}&body=${encodeURIComponent(
    `Hallo ${invite.club},\n\nüber diesen Link meldet ihr eure ${word}, die Bodenmusik und eure Kampfrichter für „${competitionName}“:\n\n${link}\n\nBitte den Link nicht weitergeben.\n`)}`;
  return (
    <Sheet open title={`Einladung für ${invite.club}`} onClose={onClose} footer={<Button onClick={onClose}>Fertig</Button>}>
      <div className="flex flex-col gap-4 items-center text-center">
        <Alert tone="warning" className="text-left w-full">
          Der Link wird nur jetzt angezeigt. Bitte gleich kopieren oder per E-Mail senden. Wer den Link hat, kann für diesen Verein melden.
        </Alert>
        <QrCode value={link} size={200} label={`QR-Code der Einladung für ${invite.club}`} />
        <Input readOnly value={link} onFocus={e => e.currentTarget.select()} className="text-xs font-mono" aria-label="Einladungslink" />
        <div className="grid grid-cols-2 gap-2 w-full">
          <Button variant="secondary" icon={<Copy className="w-5 h-5" aria-hidden />} onClick={() => void copy()}>Kopieren</Button>
          <a href={mail} className="inline-flex items-center justify-center gap-2 rounded-lg font-semibold min-h-[48px] px-4 bg-blue-700 text-white hover:bg-blue-800">
            <Mail className="w-5 h-5" aria-hidden />E-Mail
          </a>
        </div>
      </div>
    </Sheet>
  );
};
