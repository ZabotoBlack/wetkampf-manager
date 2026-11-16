import React, { useEffect, useState } from 'react';
import { Award, ClipboardList, DatabaseBackup, FileSpreadsheet, Ruler } from 'lucide-react';
import { useToast } from '../../components/Toast';
import { Alert, Button, Field, Input, Section, Select, Spinner, cx } from '../../components/ui';
import { navigate } from '../../services/router';
import { downloadFile, wk } from '../../services/wkApi';
import { printLink, type PrintDoc } from './PrintDocs';
import type { OfficeProps } from './OfficeApp';
import type { WkCertificateLayout, WkFieldPosition } from '../../types';

const FIELDS: [string, string][] = [
  ['name', 'Name (Vor- und Nachname)'], ['vorname', 'Vorname'], ['nachname', 'Nachname'], ['verein', 'Verein'],
  ['jahrgang', 'Jahrgang'], ['wettkampfklasse', 'Wettkampfklasse'], ['platz', 'Platz'], ['punkte', 'Punkte'],
  ['wettkampf', 'Wettkampf'], ['datum', 'Datum'],
];

/** Class filter as tappable chips; nothing selected = all classes. */
const ClassChips: React.FC<{ codes: string[]; value: string[]; onChange: (v: string[]) => void }> = ({ codes, value, onChange }) => (
  <div>
    <p className="text-sm font-medium text-gray-700 mb-1">Klassen <span className="font-normal text-gray-500">(keine Auswahl = alle)</span></p>
    <div className="flex flex-wrap gap-2">
      {codes.map(code => {
        const on = value.includes(code);
        return (
          <button key={code} type="button" aria-pressed={on} onClick={() => onChange(on ? value.filter(c => c !== code) : [...value, code])}
            className={cx('min-h-[40px] px-3 rounded-full text-sm font-semibold border',
              on ? 'bg-blue-700 border-blue-700 text-white' : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50')}>
            {code}
          </button>
        );
      })}
    </div>
  </div>
);

export const Printing: React.FC<OfficeProps> = ({ role, competition }) => {
  const toast = useToast();
  const cid = competition.id;
  const codes = competition.classes.map(c => c.code);
  const canPrint = role === 'organiser' || role === 'secretary' || role === 'head_judge';
  const canLayout = role === 'organiser' || role === 'secretary';
  const [resultClasses, setResultClasses] = useState<string[]>([]);
  const [certClasses, setCertClasses] = useState<string[]>([]);
  const [maxPlace, setMaxPlace] = useState('');
  const [provisional, setProvisional] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  const get = async (what: string, path: string, name: string) => {
    setBusy(what);
    try {
      await downloadFile(path, name);
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <PrintLists cid={cid} codes={codes} />
      <Section title={<span className="flex items-center gap-2"><FileSpreadsheet className="w-5 h-5" aria-hidden />Ergebnisliste (Excel)</span>}>
        <div className="flex flex-col gap-3">
          <ClassChips codes={codes} value={resultClasses} onChange={setResultClasses} />
          <Button busy={busy === 'results'} className="self-start"
            onClick={() => void get('results', wk.files.results(cid, resultClasses.join(',') || undefined), 'Ergebnisse.xlsx')}>
            Ergebnisliste herunterladen
          </Button>
          <p className="text-sm text-gray-500">Ein Blatt pro Klasse: Platz, Startnummer, Name, Jahrgang, Verein, Gerätewertungen, Gesamt.</p>
        </div>
      </Section>

      {canPrint && (
        <Section title={<span className="flex items-center gap-2"><Award className="w-5 h-5" aria-hidden />Urkunden</span>}>
          <div className="flex flex-col gap-3">
            <ClassChips codes={codes} value={certClasses} onChange={setCertClasses} />
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Nur Plätze 1 bis" hint="leer = alle">
                {id => <Input id={id} value={maxPlace} inputMode="numeric" onChange={e => setMaxPlace(e.target.value.replace(/\D/g, ''))} />}
              </Field>
              <label className="flex items-center gap-3 min-h-[48px] text-sm sm:mt-6">
                <input type="checkbox" className="w-5 h-5" checked={provisional} onChange={e => setProvisional(e.target.checked)} />
                Auch vorläufige Ergebnisse drucken
              </label>
            </div>
            <div className="flex flex-col sm:flex-row gap-2">
              <Button busy={busy === 'certs'} onClick={() => void get('certs', wk.files.certificates(cid, {
                classes: certClasses.join(',') || undefined, max_place: maxPlace ? Number(maxPlace) : undefined, provisional,
              }), 'Urkunden.pdf')}>Urkunden (PDF)</Button>
              <Button variant="secondary" busy={busy === 'cal'} icon={<Ruler className="w-5 h-5" aria-hidden />}
                onClick={() => void get('cal', wk.files.calibration(cid), 'Urkunden_Probedruck.pdf')}>Probedruck</Button>
            </div>
            <p className="text-sm text-gray-500">Gedruckt wird nur der Text, passend auf eure vorgedruckten Urkunden. Mit dem Probedruck prüft ihr die Positionen.</p>
          </div>
        </Section>
      )}

      {canLayout && <LayoutEditor cid={cid} />}

      {role === 'organiser' && (
        <Section title={<span className="flex items-center gap-2"><DatabaseBackup className="w-5 h-5" aria-hidden />Sicherung</span>}>
          <p className="text-sm text-gray-600 mb-3">Kompletter Wettkampf mit allen Eingaben als Datei – zum Archivieren oder als zusätzliche Sicherung.</p>
          <Button variant="secondary" busy={busy === 'export'} onClick={() => void get('export', wk.files.export(cid), `${cid}-export.json`)}>
            Wettkampf exportieren (JSON)
          </Button>
        </Section>
      )}
    </div>
  );
};

const LayoutEditor: React.FC<{ cid: string }> = ({ cid }) => {
  const toast = useToast();
  const [layout, setLayout] = useState<WkCertificateLayout | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { wk.layout(cid).then(setLayout).catch(err => setError(err.message)); }, [cid]);

  const update = (name: string, pos: WkFieldPosition | null) => setLayout(l => {
    if (!l) return l;
    const fields = { ...l.fields };
    if (pos) fields[name] = pos;
    else delete fields[name];
    return { ...l, fields };
  });

  const save = async () => {
    if (!layout) return;
    setBusy(true);
    setError(null);
    try {
      setLayout(await wk.setLayout(cid, layout));
      toast('Urkunden-Layout gespeichert');
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title={<span className="flex items-center gap-2"><Ruler className="w-5 h-5" aria-hidden />Urkunden-Layout</span>}
      actions={<Button size="sm" busy={busy} disabled={!layout} onClick={() => void save()}>Speichern</Button>}>
      {error && <Alert tone="error" className="mb-3">{error}</Alert>}
      {!layout ? <Spinner /> : (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-gray-600">Positionen in mm von der linken oberen Ecke; y ist die Grundlinie der Schrift.</p>
          <div className="grid grid-cols-2 gap-3 max-w-sm">
            <Field label="Seitenbreite (mm)">{id => <Input id={id} value={layout.page_width_mm} inputMode="decimal" onChange={e => setLayout({ ...layout, page_width_mm: e.target.value })} />}</Field>
            <Field label="Seitenhöhe (mm)">{id => <Input id={id} value={layout.page_height_mm} inputMode="decimal" onChange={e => setLayout({ ...layout, page_height_mm: e.target.value })} />}</Field>
          </div>
          <ul className="flex flex-col divide-y divide-gray-100 border-t border-gray-100">
            {FIELDS.map(([name, label]) => {
              const pos = layout.fields[name];
              return (
                <li key={name} className="py-3 flex flex-col md:flex-row md:items-center gap-2">
                  <label className="flex items-center gap-3 min-h-[44px] md:w-56">
                    <input type="checkbox" className="w-5 h-5" checked={!!pos}
                      onChange={e => update(name, e.target.checked ? { x_mm: '105', y_mm: '150', size_pt: 14, align: 'center' } : null)} />
                    <span className="font-medium">{label}</span>
                  </label>
                  {pos && (
                    <div className="grid grid-cols-4 gap-2 flex-1">
                      <Input aria-label={`${label} x (mm)`} value={pos.x_mm} inputMode="decimal" placeholder="x" onChange={e => update(name, { ...pos, x_mm: e.target.value })} />
                      <Input aria-label={`${label} y (mm)`} value={pos.y_mm} inputMode="decimal" placeholder="y" onChange={e => update(name, { ...pos, y_mm: e.target.value })} />
                      <Input aria-label={`${label} Schriftgröße (pt)`} value={String(pos.size_pt)} inputMode="numeric"
                        onChange={e => update(name, { ...pos, size_pt: Number(e.target.value.replace(/\D/g, '')) || 0 })} />
                      <Select aria-label={`${label} Ausrichtung`} value={pos.align} onChange={e => update(name, { ...pos, align: e.target.value as WkFieldPosition['align'] })}>
                        <option value="left">links</option><option value="center">mittig</option><option value="right">rechts</option>
                      </Select>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          <p className="text-xs text-gray-500">Spalten: x · y · Schriftgröße (pt) · Ausrichtung</p>
        </div>
      )}
    </Section>
  );
};

/** Lists printed by the browser (or saved as PDF from its print dialog). */
const PrintLists: React.FC<{ cid: string; codes: string[] }> = ({ cid, codes }) => {
  const [rounds, setRounds] = useState<number[] | null>(null);
  const [dg, setDg] = useState('');
  const [classes, setClasses] = useState<string[]>([]);
  useEffect(() => {
    wk.panels(cid).then(p => setRounds([...new Set(p.map(x => x.durchgang))].sort((a, b) => a - b))).catch(() => setRounds([]));
  }, [cid]);
  const open = (doc: PrintDoc, params: Record<string, string | undefined> = {}) => navigate(printLink(cid, doc, params));
  const noRounds = rounds !== null && rounds.length === 0;

  return (
    <Section title={<span className="flex items-center gap-2"><ClipboardList className="w-5 h-5" aria-hidden />Listen zum Drucken</span>}>
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-2">
          <p className="font-medium">Vor dem Wettkampf</p>
          <div className="flex flex-col sm:flex-row sm:items-end gap-2">
            <Field label="Durchgang" className="sm:w-56">
              {id => (
                <Select id={id} value={dg} onChange={e => setDg(e.target.value)} disabled={!rounds?.length}>
                  <option value="">Alle Durchgänge</option>
                  {rounds?.map(r => <option key={r} value={r}>Durchgang {r}</option>)}
                </Select>
              )}
            </Field>
            <Button variant="secondary" disabled={noRounds} onClick={() => open('startliste', { dg })}>Startlisten</Button>
            <Button variant="secondary" disabled={noRounds} onClick={() => open('kampfrichter', { dg })}>Kampfrichterzettel</Button>
            <Button variant="secondary" onClick={() => open('teilnehmer')}>Teilnehmerliste</Button>
          </div>
          <p className="text-sm text-gray-500">
            {noRounds ? 'Startlisten und Kampfrichterzettel gibt es, sobald die Durchgänge angelegt sind. '
              : 'Startlisten und Kampfrichterzettel je Gerät, in Startreihenfolge. '}
            Die Kampfrichterzettel sind auch die Vorlage für die Papier-Eingabe im Rechenbüro.
          </p>
        </div>
        <div className="flex flex-col gap-2">
          <p className="font-medium">Nach dem Wettkampf</p>
          <ClassChips codes={codes} value={classes} onChange={setClasses} />
          <div className="flex flex-col sm:flex-row gap-2">
            <Button variant="secondary" onClick={() => open('ergebnisse', { classes: classes.join(',') || undefined })}>Ergebnislisten</Button>
            <Button variant="secondary" onClick={() => open('siegerehrung', { classes: classes.join(',') || undefined })}>Siegerehrung</Button>
          </div>
          <p className="text-sm text-gray-500">Siegerehrung: Plätze 1–3 je Klasse in Aufruf-Reihenfolge, mit der Zahl der benötigten Medaillen.</p>
        </div>
        <p className="text-sm text-gray-500">Die Liste öffnet sich als Seite; „Drucken / PDF“ druckt sie oder speichert sie als PDF (Drucker „Als PDF speichern“).</p>
      </div>
    </Section>
  );
};
