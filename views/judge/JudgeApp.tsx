import React, { useEffect, useRef, useState } from 'react';
import { Gavel, KeyRound } from 'lucide-react';
import { navigate, type Route } from '../../services/router';
import { wk, WkError } from '../../services/wkApi';
import { Alert, Button, Field, Input, Select, Spinner } from '../../components/ui';
import { JudgePad } from './JudgePad';
import type { WkCompetitionListItem, WkMe } from '../../types';

/** #/kampfrichter[?wk=<competition>&pin=<PIN>] – the QR code on the seat card carries both. */
export const JudgeApp: React.FC<{ route: Route }> = ({ route }) => {
  const [me, setMe] = useState<WkMe | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [preset, setPreset] = useState<string | null>(route.query.get('wk'));
  const linkCompetition = route.query.get('wk');
  const linkPin = route.query.get('pin');
  const hadLink = useRef(!!(linkCompetition && linkPin));

  useEffect(() => {          // existing session (not when opened from a QR code)
    if (!hadLink.current) wk.me().then(m => setMe(m?.kind === 'seat' ? m : null)).catch(() => setMe(null));
  }, []);

  useEffect(() => {          // QR code / link: log in with the PIN from the link
    if (!linkCompetition || !linkPin) return;
    setMe(undefined);
    setPreset(linkCompetition);
    navigate('/kampfrichter', true);          // the PIN does not stay in the address bar
    wk.seatLogin(linkCompetition, linkPin)
      .then(() => wk.me())
      .then(m => { setError(null); setMe(m); })
      .catch(err => {
        setError(err instanceof Error ? err.message : String(err));
        setMe(null);
      });
  }, [linkCompetition, linkPin]);

  const logout = async () => {
    await wk.logout().catch(() => undefined);
    setMe(null);
  };

  if (me === undefined) return <div className="min-h-screen bg-gray-100"><Spinner /></div>;
  if (!me) return <SeatLogin initialError={error} presetCompetition={preset} onLoggedIn={setMe} />;
  return <JudgePad me={me} onLogout={() => void logout()} onSessionLost={() => setMe(null)} />;
};

const SeatLogin: React.FC<{ initialError: string | null; presetCompetition: string | null;
  onLoggedIn: (me: WkMe) => void }> = ({ initialError, presetCompetition, onLoggedIn }) => {
  const [competitions, setCompetitions] = useState<WkCompetitionListItem[] | null>(null);
  const [cid, setCid] = useState(presetCompetition ?? '');
  const [pin, setPin] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(initialError);

  useEffect(() => {
    wk.publicCompetitions().then(list => {
      setCompetitions(list);
      if (!presetCompetition && list.length) setCid(list[0].id);
    }).catch(() => setCompetitions([]));
  }, [presetCompetition]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pin.length !== 6 || !cid) return;
    setBusy(true);
    setError(null);
    try {
      await wk.seatLogin(cid, pin);
      const me = await wk.me();
      if (me) onLoggedIn(me);
    } catch (err) {
      setError(err instanceof WkError ? err.message : String(err));
      setPin('');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col">
      <header className="bg-emerald-700 text-white">
        <div className="max-w-md mx-auto px-4 py-3 flex items-center gap-2">
          <a href="#/" className="font-semibold flex items-center gap-2"><Gavel className="w-5 h-5" aria-hidden />Kampfrichter</a>
        </div>
      </header>
      <main className="flex-1 w-full max-w-md mx-auto px-4 py-8">
        <form onSubmit={submit} className="bg-white rounded-2xl shadow-lg p-5 flex flex-col gap-5">
          <div className="text-center">
            <div className="bg-emerald-100 text-emerald-700 w-14 h-14 rounded-full flex items-center justify-center mx-auto mb-3">
              <KeyRound className="w-7 h-7" aria-hidden />
            </div>
            <h1 className="text-xl font-bold text-gray-900">Am Kampfrichterplatz anmelden</h1>
            <p className="text-sm text-gray-600 mt-1">
              QR-Code auf dem Platzzettel scannen – oder die 6-stellige PIN hier eingeben.
            </p>
          </div>
          {error && <Alert tone="error">{error}</Alert>}
          {competitions && competitions.length > 1 && (
            <Field label="Wettkampf">
              {id => (
                <Select id={id} value={cid} onChange={e => setCid(e.target.value)}>
                  {competitions.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                </Select>
              )}
            </Field>
          )}
          {competitions && competitions.length === 0 && !presetCompetition && (
            <Alert tone="warning">Es ist noch kein Wettkampf angelegt.</Alert>
          )}
          <Field label="PIN">
            {id => (
              <Input id={id} value={pin} autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}"
                maxLength={6} placeholder="••••••" aria-describedby={`${id}-hint`}
                onChange={e => setPin(e.target.value.replace(/\D/g, '').slice(0, 6))}
                className="text-center text-4xl tracking-[0.4em] font-mono min-h-[72px] wk-num" />
            )}
          </Field>
          <Button type="submit" size="lg" block busy={busy} disabled={pin.length !== 6 || !cid}
            className="bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800 disabled:bg-emerald-300">
            Anmelden
          </Button>
          <p className="text-xs text-gray-500 text-center">
            Die PIN bekommst du von der Kampfrichtereinsatzleitung. Sie gilt nur für deinen Platz.
          </p>
        </form>
      </main>
    </div>
  );
};
