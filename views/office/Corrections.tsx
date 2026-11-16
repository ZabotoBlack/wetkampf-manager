import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { History, Pencil, Search } from 'lucide-react';
import { Alert, Badge, Button, EmptyState, Input, Section, Segmented, Spinner } from '../../components/ui';
import { wk } from '../../services/wkApi';
import { STATUS_LABEL, fmt, fmtDateTime, fullName } from '../../services/wkText';
import { CorrectionSheet } from '../shared/CorrectionSheet';
import type { OfficeProps } from './OfficeApp';
import type { WkAuditEntry, WkEntry, WkPerformance } from '../../types';

const ACTION_LABEL: Record<string, string> = {
  e_mark: 'E-Note', difficulty: 'D-Eingabe', neutral: 'Neutraler Abzug', confirm: 'Freigegeben',
  paper_entry: 'Papiereingabe', correction: 'Korrektur', defer: 'Zurückgestellt', not_started: 'Nicht angetreten',
};

const KEY_LABEL: Record<string, string> = { d: 'D', neutral: 'nA', attempt: 'Sprung' };

const show = (value: unknown): string => {
  if (value === null || value === undefined) return '–';
  if (typeof value === 'string') return /^\d+\.\d+$/.test(value) ? fmt(value) : value;
  if (Array.isArray(value)) return value.map(show).join(' / ');
  if (typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .filter(([k, v]) => v !== null && v !== undefined && !(k === 'attempt' && v === 1))
      .map(([k, v]) => (k === 'marks' ? show(v) : `${KEY_LABEL[k] ?? k} ${show(v)}`)).join(', ');
  }
  return String(value);
};

const change = (old: unknown, next: unknown) =>
  old === null || old === undefined ? show(next) : `${show(old)} → ${show(next)}`;

/** Find a performance, see its marks and audit trail, correct a published score. */
export const Corrections: React.FC<OfficeProps> = ({ competition }) => {
  const cid = competition.id;
  const [entries, setEntries] = useState<WkEntry[] | null>(null);
  const [search, setSearch] = useState('');
  const [entry, setEntry] = useState<WkEntry | null>(null);
  const [apparatus, setApparatus] = useState(competition.apparatus[0]);
  const [view, setView] = useState<WkPerformance | null>(null);
  const [audit, setAudit] = useState<WkAuditEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [correcting, setCorrecting] = useState(false);

  useEffect(() => { wk.entries(cid).then(setEntries).catch(err => setError(err.message)); }, [cid]);

  const hits = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle || !entries) return [];
    return entries.filter(e => `${fullName(e)} ${e.club} ${e.start_number ?? ''}`.toLowerCase().includes(needle)
      || String(e.start_number) === needle).slice(0, 12);
  }, [entries, search]);

  const load = useCallback(async () => {
    if (!entry) return;
    setView(null);
    try {
      const [v, a] = await Promise.all([wk.performance(cid, entry.id, apparatus), wk.audit(cid, entry.id, apparatus)]);
      setView(v);
      setAudit(a);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [cid, entry, apparatus]);
  useEffect(() => { void load(); }, [load]);

  const eRoles = view ? [...new Set([...Object.keys(view.marks), ...view.missing])].sort((a, b) => a.localeCompare(b)) : [];

  return (
    <div className="flex flex-col gap-4">
      <Section title="Übung suchen">
        <label className="relative block">
          <span className="sr-only">Name oder Startnummer</span>
          <Search className="w-5 h-5 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden />
          <Input value={search} onChange={e => setSearch(e.target.value)} placeholder="Name oder Startnummer" className="pl-10" type="search" autoFocus />
        </label>
        {hits.length > 0 && (
          <ul className="mt-2 divide-y divide-gray-100 rounded-lg border border-gray-200">
            {hits.map(e => (
              <li key={e.id}>
                <button type="button" onClick={() => { setEntry(e); setSearch(''); }}
                  className="w-full text-left px-3 py-2 min-h-[48px] hover:bg-gray-50">
                  <span className="font-medium">{e.start_number ? `#${e.start_number} ` : ''}{fullName(e)}</span>
                  <span className="text-sm text-gray-500"> · {e.club} · {e.class_code}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>
      {error && <Alert tone="error">{error}</Alert>}
      {!entry ? (
        <Section><EmptyState icon={<Pencil className="w-12 h-12" />} title="Turnerin oder Turner suchen">
          Korrigiert werden freigegebene Wertungen – mit Begründung, z. B. nach einer schriftlichen Anfrage. Jede Änderung wird protokolliert.
        </EmptyState></Section>
      ) : (
        <>
          <Section title={`${fullName(entry)} · ${entry.club}`}>
            <Segmented label="Gerät" value={apparatus} onChange={setApparatus}
              options={competition.apparatus.map(a => ({ value: a, label: a }))} />
            {!view ? (!error && <Spinner />) : (
              <div className="mt-4 flex flex-col gap-3">
                <p className="flex items-center gap-2">Status: <Badge tone={view.status === 'confirmed' ? 'success' : 'neutral'}>{STATUS_LABEL[view.status]}</Badge></p>
                <dl className="grid grid-cols-3 sm:grid-cols-6 gap-2 text-center">
                  {[['D', view.d], ...eRoles.map(r => [r, view.marks[r] ?? null]), ['nA', view.neutral], ['Endnote', view.final]].map(([k, v]) => (
                    <div key={k} className="rounded-lg bg-gray-50 py-2">
                      <dt className="text-xs text-gray-500">{k}</dt>
                      <dd className="font-semibold wk-num">{fmt(v)}</dd>
                    </div>
                  ))}
                </dl>
                <Button disabled={view.status !== 'confirmed'} icon={<Pencil className="w-5 h-5" aria-hidden />} onClick={() => setCorrecting(true)}>
                  Wertung korrigieren
                </Button>
              </div>
            )}
          </Section>
          <Section flush title={<span className="flex items-center gap-2"><History className="w-5 h-5" aria-hidden />Protokoll</span>}>
            {audit.length === 0 ? <p className="p-4 text-sm text-gray-500">Noch keine Einträge.</p> : (
              <ol className="divide-y divide-gray-100">
                {audit.map((a, i) => (
                  <li key={i} className="px-4 py-2 text-sm">
                    <p><strong>{ACTION_LABEL[a.action] ?? a.action}</strong>{a.field ? ` · ${a.field}` : ''}
                      {(a.old !== null || a.new !== null) && <span className="wk-num"> · {change(a.old, a.new)}</span>}</p>
                    <p className="text-gray-500">{fmtDateTime(a.at)} · {a.actor}</p>
                    {a.reason && <p className="text-gray-700">Grund: {a.reason}</p>}
                  </li>
                ))}
              </ol>
            )}
          </Section>
        </>
      )}
      {correcting && entry && (
        <CorrectionSheet cid={cid} entryId={entry.id} name={fullName(entry)} apparatus={apparatus} eRoles={eRoles}
          onClose={() => setCorrecting(false)} onDone={() => { setCorrecting(false); void load(); }} />
      )}
    </div>
  );
};
