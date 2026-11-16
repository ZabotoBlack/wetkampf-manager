import React, { useMemo, useRef, useState } from 'react';
import { Download, FileSpreadsheet, Music, Upload } from 'lucide-react';
import { useToast } from '../../components/Toast';
import { Alert, Badge, Button, Field, Input, Section, Segmented, Select, Sheet } from '../../components/ui';
import { downloadFile, musicUrl, wk } from '../../services/wkApi';
import { PROGRAM_LABEL, fullName, gymnastsWord, issueText } from '../../services/wkText';
import type { WkClass, WkCompetition, WkEntry, WkImportResult, WkJudge } from '../../types';

const yearRange = (c: WkClass) =>
  c.jahrgang_min && c.jahrgang_max ? (c.jahrgang_min === c.jahrgang_max ? `Jg. ${c.jahrgang_min}` : `Jg. ${c.jahrgang_min}–${c.jahrgang_max}`)
    : c.jahrgang_min ? `Jg. ${c.jahrgang_min} und jünger` : c.jahrgang_max ? `Jg. ${c.jahrgang_max} und älter` : 'alle Jahrgänge';

const accepts = (c: WkClass, year: number) =>
  (c.jahrgang_min === null || year >= c.jahrgang_min) && (c.jahrgang_max === null || year <= c.jahrgang_max);

function defaultLevels(cls: WkClass | undefined, apparatus: string[], keep: Record<string, string> = {}) {
  const levels: Record<string, string> = {};
  if (!cls) return levels;
  for (const app of apparatus) {
    const allowed = cls.levels[app] ?? [];
    levels[app] = allowed.includes(keep[app]) ? keep[app] : allowed.length === 1 ? allowed[0] : '';
  }
  return levels;
}

/** New entry (club portal, organiser's late entry) or changing the declared levels. */
export const EntrySheet: React.FC<{ competition: WkCompetition; entry?: WkEntry; fixedClub?: string | null;
  knownClubs?: string[]; onClose: () => void; onSaved: (entry: WkEntry) => void }> = ({
  competition, entry, fixedClub, knownClubs = [], onClose, onSaved,
}) => {
  const toast = useToast();
  const [club, setClub] = useState(entry?.club ?? fixedClub ?? '');
  const [firstName, setFirstName] = useState(entry?.first_name ?? '');
  const [lastName, setLastName] = useState(entry?.last_name ?? '');
  const [birthYear, setBirthYear] = useState(entry ? String(entry.birth_year) : '');
  const [classCode, setClassCode] = useState(entry?.class_code ?? '');
  const [levels, setLevels] = useState<Record<string, string>>(entry?.levels ?? {});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const editing = !!entry;
  const year = /^\d{4}$/.test(birthYear) ? Number(birthYear) : null;
  const cls = competition.classes.find(c => c.code === classCode);

  const classOptions = useMemo(() => {
    const list = [...competition.classes];
    if (year) list.sort((a, b) => Number(accepts(b, year)) - Number(accepts(a, year)));
    return list;
  }, [competition.classes, year]);

  const chooseClass = (code: string) => {
    setClassCode(code);
    setLevels(l => defaultLevels(competition.classes.find(c => c.code === code), competition.apparatus, l));
  };

  const missing = !club.trim() || !firstName.trim() || !lastName.trim() || !year || !cls
    || competition.apparatus.some(a => !levels[a]);

  const save = async () => {
    if (missing) return setError('Bitte alle Felder ausfüllen.');
    setBusy(true);
    setError(null);
    try {
      const saved = editing
        ? await wk.updateLevels(competition.id, entry.id, levels)
        : await wk.addEntry(competition.id, { club: club.trim(), first_name: firstName.trim(), last_name: lastName.trim(),
          birth_year: year!, class_code: classCode, levels });
      toast(editing ? 'Stufen gespeichert' : `${fullName(saved)} gemeldet`);
      onSaved(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open wide title={editing ? `Stufen ändern · ${fullName(entry)}` : `${gymnastsWord(competition, false)} melden`}
      onClose={onClose} footer={<>
        <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
        <Button busy={busy} disabled={missing} onClick={() => void save()}>{editing ? 'Speichern' : 'Melden'}</Button>
      </>}>
      <form className="flex flex-col gap-4" onSubmit={e => { e.preventDefault(); void save(); }}>
        {error && <Alert tone="error">{error}</Alert>}
        {editing ? (
          <p className="text-sm text-gray-600">
            {entry.club} · Jg. {entry.birth_year} · {entry.class_code}. Name, Jahrgang oder Klasse falsch? Dann die Meldung
            zurückziehen und neu melden.
          </p>
        ) : (
          <>
            {!fixedClub && (
              <Field label="Verein">
                {id => <>
                  <Input id={id} list={`${id}-clubs`} value={club} onChange={e => setClub(e.target.value)} autoComplete="off" />
                  <datalist id={`${id}-clubs`}>{knownClubs.map(c => <option key={c} value={c} />)}</datalist>
                </>}
              </Field>
            )}
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Vorname">{id => <Input id={id} value={firstName} onChange={e => setFirstName(e.target.value)} autoComplete="off" autoFocus />}</Field>
              <Field label="Nachname">{id => <Input id={id} value={lastName} onChange={e => setLastName(e.target.value)} autoComplete="off" />}</Field>
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Jahrgang">
                {id => <Input id={id} value={birthYear} inputMode="numeric" maxLength={4} placeholder="z. B. 2015"
                  onChange={e => setBirthYear(e.target.value.replace(/\D/g, ''))} />}
              </Field>
              <Field label="Wettkampfklasse"
                error={year && cls && !accepts(cls, year) ? `Jahrgang ${year} passt nicht zu ${cls.code} (${yearRange(cls)}).` : null}>
                {id => (
                  <Select id={id} value={classCode} onChange={e => chooseClass(e.target.value)}>
                    <option value="">Bitte wählen</option>
                    {classOptions.map(c => (
                      <option key={c.code} value={c.code}>
                        {c.code} · {c.level ?? PROGRAM_LABEL[c.program]} · {yearRange(c)}{year && !accepts(c, year) ? ' (Jahrgang passt nicht)' : ''}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </div>
          </>
        )}
        {cls?.program.startsWith('KM') && (
          <div className="rounded-lg bg-gray-50 border border-gray-200 px-3 py-2">
            <p className="text-sm text-gray-600">Leistungsklasse</p>
            <p className="font-semibold">{cls.level} <span className="font-normal text-gray-600">– gilt für alle Geräte (Kür)</span></p>
          </div>
        )}
        {cls && !cls.program.startsWith('KM') && (
          <fieldset className="flex flex-col gap-3">
            <legend className="text-sm font-medium text-gray-700 mb-1">P-Stufe pro Gerät</legend>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {competition.apparatus.map(app => {
                const allowed = cls.levels[app] ?? [];
                return (
                  <Field key={app} label={app}>
                    {id => allowed.length === 1 ? (
                      <p id={id} className="min-h-[48px] flex items-center px-3 rounded-lg bg-gray-100 font-semibold">{allowed[0]}</p>
                    ) : (
                      <Select id={id} value={levels[app] ?? ''} onChange={e => setLevels(l => ({ ...l, [app]: e.target.value }))}>
                        <option value="">–</option>
                        {allowed.map(l => <option key={l} value={l}>{l}</option>)}
                      </Select>
                    )}
                  </Field>
                );
              })}
            </div>
          </fieldset>
        )}
        <button type="submit" hidden aria-hidden tabIndex={-1} />
      </form>
    </Sheet>
  );
};

/** Boden music (Verein_Nachname_Vorname is set automatically). */
export const MusicSheet: React.FC<{ cid: string; entry: WkEntry; canUpload: boolean; onClose: () => void;
  onSaved: () => void }> = ({ cid, entry, canUpload, onClose, onSaved }) => {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > 15 * 1024 * 1024) return setError('Die Musikdatei ist zu groß (höchstens 15 MB).');
    setBusy(true);
    setError(null);
    try {
      const result = await wk.uploadMusic(cid, entry.id, file);
      toast(`Musik gespeichert als ${result.music}`);
      setVersion(v => v + 1);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  };

  return (
    <Sheet open title={`Bodenmusik · ${fullName(entry)}`} onClose={onClose}
      footer={<Button variant="secondary" onClick={onClose}>Fertig</Button>}>
      <div className="flex flex-col gap-4">
        {error && <Alert tone="error">{error}</Alert>}
        {entry.music || version ? (
          <div className="rounded-lg border border-gray-200 p-3">
            <p className="text-sm font-medium flex items-center gap-2"><Music className="w-4 h-4" aria-hidden />{entry.music ?? 'Neue Musik'}</p>
            <audio key={version} controls preload="none" src={`${musicUrl(cid, entry.id)}?v=${version}`} className="w-full mt-2">
              <track kind="captions" />
            </audio>
          </div>
        ) : <p className="text-gray-600">Noch keine Musik hochgeladen.</p>}
        {canUpload && (
          <>
            <input ref={input} type="file" accept=".mp3,.wav,.m4a,audio/mpeg,audio/wav,audio/mp4" className="hidden"
              onChange={e => void upload(e.target.files?.[0])} />
            <Button size="lg" busy={busy} icon={<Upload className="w-5 h-5" aria-hidden />} onClick={() => input.current?.click()}>
              {entry.music ? 'Andere Musik hochladen' : 'Musik hochladen'}
            </Button>
            <p className="text-sm text-gray-500">MP3, WAV oder M4A, höchstens 15 MB. Der Dateiname wird automatisch „Verein_Nachname_Vorname“.</p>
          </>
        )}
      </div>
    </Sheet>
  );
};

/** Registering a judge (club for itself, organiser for any club). */
export const JudgeSheet: React.FC<{ competition: WkCompetition; fixedClub?: string | null; knownClubs?: string[];
  onClose: () => void; onSaved: (judge: WkJudge) => void }> = ({ competition, fixedClub, knownClubs = [], onClose, onSaved }) => {
  const toast = useToast();
  const [club, setClub] = useState(fixedClub ?? '');
  const [name, setName] = useState('');
  const [area, setArea] = useState<'P' | 'LK'>('P');
  const [license, setLicense] = useState('');
  const [excluded, setExcluded] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const incomplete = !club.trim() || !name.trim() || !license.trim();

  const save = async () => {
    if (incomplete) return setError('Bitte Name und Lizenz angeben.');
    setBusy(true);
    setError(null);
    try {
      const judge = await wk.addJudge(competition.id, { club: club.trim(), name: name.trim(), area, license: license.trim(),
        excluded_apparatus: excluded || null });
      toast(`${judge.name} als Kampfrichter gemeldet`);
      onSaved(judge);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open title="Kampfrichter melden" onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} disabled={incomplete} onClick={() => void save()}>Melden</Button>
    </>}>
      <form className="flex flex-col gap-4" onSubmit={e => { e.preventDefault(); void save(); }}>
        {error && <Alert tone="error">{error}</Alert>}
        {!fixedClub && (
          <Field label="Verein">
            {id => <>
              <Input id={id} list={`${id}-clubs`} value={club} onChange={e => setClub(e.target.value)} autoComplete="off" />
              <datalist id={`${id}-clubs`}>{knownClubs.map(c => <option key={c} value={c} />)}</datalist>
            </>}
          </Field>
        )}
        <Field label="Name">{id => <Input id={id} value={name} onChange={e => setName(e.target.value)} autoFocus autoComplete="off" />}</Field>
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium text-gray-700">Bereich</span>
          <Segmented label="Bereich" value={area} onChange={setArea}
            options={[{ value: 'P', label: 'P-Stufen' }, { value: 'LK', label: 'Kür (LK)' }]} />
        </div>
        <Field label="Lizenz" hint="z. B. „D-Lizenz, gültig bis 2027“">
          {id => <Input id={id} value={license} onChange={e => setLicense(e.target.value)} autoComplete="off" />}
        </Field>
        <Field label="Gerät, das nicht gewertet werden soll (optional)">
          {id => (
            <Select id={id} value={excluded} onChange={e => setExcluded(e.target.value)}>
              <option value="">– keins –</option>
              {competition.apparatus.map(a => <option key={a} value={a}>{a}</option>)}
            </Select>
          )}
        </Field>
        <button type="submit" hidden aria-hidden tabIndex={-1} />
      </form>
    </Sheet>
  );
};

/** Excel bulk registration: template → fill in → upload; a file with errors imports nothing. */
export const ImportPanel: React.FC<{ competition: WkCompetition; asClub: boolean; disabled?: boolean;
  onImported: () => void }> = ({ competition, asClub, disabled, onImported }) => {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<WkImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const r = await wk.importEntries(competition.id, file);
      setResult(r);
      toast(`${r.created.length} ${gymnastsWord(competition)} importiert`);
      onImported();
    } catch (err) {
      const body = (err as { body?: unknown }).body as Partial<WkImportResult> | undefined;
      if (body?.errors?.length) setResult({ created: [], skipped: [], errors: body.errors });
      else setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  };

  return (
    <Section title="Excel-Import">
      <ol className="flex flex-col gap-4">
        <li className="flex gap-3">
          <span className="shrink-0 w-8 h-8 rounded-full bg-blue-100 text-blue-800 font-bold flex items-center justify-center">1</span>
          <div className="flex-1">
            <p className="font-medium">Vorlage herunterladen</p>
            <p className="text-sm text-gray-600 mb-2">Spalten: Vorname, Nachname, Jahrgang, Wettkampfklasse{asClub ? '' : ', Verein'} und eine Spalte pro Gerät für die P-Stufe. Bei Kür bleiben die Gerätespalten leer – die Leistungsklasse ergibt sich aus der Wettkampfklasse.</p>
            <Button variant="secondary" icon={<Download className="w-5 h-5" aria-hidden />}
              onClick={() => void downloadFile(wk.files.entryTemplate(competition.id), 'Anmeldung.xlsx').catch(e => setError(e.message))}>
              Vorlage (.xlsx)
            </Button>
          </div>
        </li>
        <li className="flex gap-3">
          <span className="shrink-0 w-8 h-8 rounded-full bg-blue-100 text-blue-800 font-bold flex items-center justify-center">2</span>
          <div className="flex-1">
            <p className="font-medium">Ausfüllen und hochladen</p>
            <p className="text-sm text-gray-600 mb-2">Enthält eine Zeile einen Fehler, wird nichts importiert. Bereits gemeldete {gymnastsWord(competition)} werden übersprungen.</p>
            <input ref={input} type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              className="hidden" onChange={e => void upload(e.target.files?.[0])} />
            <Button busy={busy} disabled={disabled} icon={<FileSpreadsheet className="w-5 h-5" aria-hidden />}
              onClick={() => input.current?.click()}>
              Datei hochladen
            </Button>
          </div>
        </li>
      </ol>
      {error && <Alert tone="error" className="mt-4">{error}</Alert>}
      {result && result.errors.length > 0 && (
        <div className="mt-4">
          <Alert tone="error" title={`Die Datei hat ${result.errors.length} Fehler – es wurde nichts importiert.`}>
            Bitte in Excel korrigieren und erneut hochladen.
          </Alert>
          <div className="overflow-x-auto mt-2">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-gray-600">
                <tr><th className="px-3 py-2 text-left">Zeile</th><th className="px-3 py-2 text-left">Spalte</th><th className="px-3 py-2 text-left">Problem</th></tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {result.errors.map((e, i) => (
                  <tr key={i}><td className="px-3 py-2 wk-num">{e.row}</td><td className="px-3 py-2">{e.column ?? '–'}</td><td className="px-3 py-2">{e.message}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {result && result.errors.length === 0 && (
        <Alert tone="success" className="mt-4" title={`${result.created.length} ${gymnastsWord(competition)} importiert`}>
          {result.skipped.length > 0 && <>Übersprungen (schon gemeldet): Zeile {result.skipped.join(', ')}. </>}
          {result.created.some(e => e.issues.length) && <>Einige Meldungen haben Hinweise – bitte in der Liste prüfen.</>}
        </Alert>
      )}
    </Section>
  );
};

/** One entry with its levels and open issues (lists in the club portal and the office). */
export const EntrySummary: React.FC<{ entry: WkEntry; apparatus: string[]; showClub?: boolean; hasMusic?: boolean;
  kuer?: boolean }> = ({ entry, apparatus, showClub, hasMusic, kuer }) => (
  <div className="min-w-0">
    <p className="font-semibold text-gray-900 truncate">
      {entry.start_number !== null && <span className="text-gray-500 font-normal wk-num mr-1">#{entry.start_number}</span>}
      {fullName(entry)}
    </p>
    <p className="text-sm text-gray-600 truncate">
      {showClub && `${entry.club} · `}Jg. {entry.birth_year} · {entry.class_code}{entry.late && ' · Nachmeldung'}
    </p>
    <div className="flex flex-wrap gap-1 mt-1">
      {kuer ? <Badge tone="neutral">{entry.levels[apparatus[0]] ?? '–'} · alle Geräte</Badge>
        : apparatus.map(a => <Badge key={a} tone="neutral">{a.slice(0, 3)} {entry.levels[a] ?? '–'}</Badge>)}
      {hasMusic && <Badge tone={entry.music ? 'success' : 'warning'}><Music className="w-3 h-3" aria-hidden />{entry.music ? 'Musik' : 'Musik fehlt'}</Badge>}
    </div>
    {entry.issues.length > 0 && (
      <ul className="mt-1 flex flex-col gap-0.5">
        {entry.issues.map(i => <li key={`${i.code}-${i.apparatus}`} className="text-xs text-amber-800">⚠ {issueText(i.code, i.apparatus)}</li>)}
      </ul>
    )}
  </div>
);
