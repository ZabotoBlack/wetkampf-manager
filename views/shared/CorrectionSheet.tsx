import React, { useEffect, useState } from 'react';
import { useToast } from '../../components/Toast';
import { Alert, Button, Field, Input, Segmented, Sheet, Spinner, Textarea } from '../../components/ui';
import { wk } from '../../services/wkApi';
import { deductionError, fmt, toMilli } from '../../services/wkText';
import { apiToPad, padToApi } from '../../components/NumberPad';
import type { WkPerformance } from '../../types';

/**
 * Correction of a published score (D1, Kampfrichtereinsatzleitung, Schiedsgericht).
 * Only changed values are sent; the reason goes into the audit log.
 */
export const CorrectionSheet: React.FC<{ cid: string; entryId: string; name: string; apparatus: string;
  eRoles?: string[]; onClose: () => void; onDone: () => void }> = ({ cid, entryId, name, apparatus, eRoles, onClose, onDone }) => {
  const toast = useToast();
  const [attempt, setAttempt] = useState(1);
  const [view, setView] = useState<WkPerformance | null>(null);
  const [d, setD] = useState('');
  const [neutral, setNeutral] = useState('');
  const [marks, setMarks] = useState<Record<string, string>>({});
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setView(null);
    wk.performance(cid, entryId, apparatus, attempt).then(v => {
      setView(v);
      setD(apiToPad(v.d));
      setNeutral(apiToPad(v.neutral));
      setMarks(Object.fromEntries(Object.entries(v.marks).map(([r, m]) => [r, apiToPad(m)])));
    }).catch(err => setError(err.message));
  }, [cid, entryId, apparatus, attempt]);

  const roles = eRoles?.length ? eRoles : Object.keys(view?.marks ?? {}).sort((a, b) => a.localeCompare(b));
  const changed = (pad: string, original: string | null | undefined) =>
    pad.trim() !== '' && toMilli(padToApi(pad)) !== toMilli(original ?? '');

  const submit = async () => {
    if (!view) return;
    const body: { reason: string; attempt: number; d?: string; neutral?: string; e_marks?: Record<string, string> } = {
      reason: reason.trim(), attempt,
    };
    if (changed(d, view.d)) body.d = padToApi(d);
    if (changed(neutral, view.neutral)) body.neutral = padToApi(neutral);
    const eMarks: Record<string, string> = {};
    for (const role of roles) {
      const value = marks[role] ?? '';
      if (changed(value, view.marks[role])) {
        const problem = deductionError(padToApi(value));
        if (problem) return setError(`${role}: ${problem}`);
        eMarks[role] = padToApi(value);
      }
    }
    if (Object.keys(eMarks).length) body.e_marks = eMarks;
    if (!body.d && !body.neutral && !body.e_marks) return setError('Es wurde nichts geändert.');
    if (!body.reason) return setError('Bitte einen Grund angeben, z. B. „schriftliche Anfrage“.');
    setBusy(true);
    setError(null);
    try {
      const score = await wk.correct(cid, entryId, apparatus, body);
      toast(`Korrigiert: ${name} ${fmt(score.final)}`);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open title={`Korrektur · ${name}`} onClose={onClose} footer={<>
      <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
      <Button busy={busy} disabled={!view || view.status !== 'confirmed'} onClick={() => void submit()}>Korrektur speichern</Button>
    </>}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-gray-600">{apparatus} · bisher <strong>{fmt(view?.final)}</strong></p>
        {apparatus === 'Sprung' && (
          <Segmented label="Sprung" value={attempt} onChange={setAttempt}
            options={[{ value: 1, label: '1. Sprung' }, { value: 2, label: '2. Sprung' }]} />
        )}
        {error && <Alert tone="error">{error}</Alert>}
        {!view ? <Spinner /> : view.status !== 'confirmed' ? (
          <Alert tone="info">Diese Wertung ist noch nicht freigegeben. Korrigiert werden nur freigegebene Wertungen.</Alert>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3">
              <Field label="D-Note">{id => <Input id={id} inputMode="decimal" value={d} onChange={e => setD(e.target.value)} className="wk-num" />}</Field>
              <Field label="Neutrale Abzüge">{id => <Input id={id} inputMode="decimal" value={neutral} onChange={e => setNeutral(e.target.value)} className="wk-num" />}</Field>
              {roles.map(role => (
                <Field key={role} label={`${role} (Abzug)`}>
                  {id => <Input id={id} inputMode="decimal" value={marks[role] ?? ''} className="wk-num"
                    onChange={e => setMarks(m => ({ ...m, [role]: e.target.value }))} />}
                </Field>
              ))}
            </div>
            <Field label="Grund" hint="Wird mit Name und Uhrzeit protokolliert.">
              {id => <Textarea id={id} value={reason} maxLength={500} placeholder="z. B. schriftliche Anfrage des Vereins"
                onChange={e => setReason(e.target.value)} className="min-h-[80px]" />}
            </Field>
          </>
        )}
      </div>
    </Sheet>
  );
};
