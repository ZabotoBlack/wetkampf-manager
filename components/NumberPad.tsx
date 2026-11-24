import React, { useEffect } from 'react';
import { Delete } from 'lucide-react';
import { cx } from './ui';

/**
 * Large on-screen number pad for point values ("1,35"). Works with touch and with a
 * hardware keyboard (digits, comma/period, Backspace, Enter).
 */
export const NumberPad: React.FC<{
  value: string; onChange: (v: string) => void; onEnter?: () => void; maxDecimals?: number; disabled?: boolean;
  keyboard?: boolean;
}> = ({ value, onChange, onEnter, maxDecimals = 2, disabled, keyboard = true }) => {
  const press = (key: string) => {
    if (disabled) return;
    if (key === 'back') return onChange(value.slice(0, -1));
    if (key === 'clear') return onChange('');
    if (key === ',') {
      if (value.includes(',')) return;
      return onChange((value || '0') + ',');
    }
    const [whole, frac] = value.split(',');
    if (frac !== undefined && frac.length >= maxDecimals) return;
    if (frac === undefined && whole.length >= 2) return;
    onChange(value === '0' ? key : value + key);
  };

  useEffect(() => {
    if (!keyboard || disabled) return;
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
      if (/^\d$/.test(e.key)) press(e.key);
      else if (e.key === ',' || e.key === '.') press(',');
      else if (e.key === 'Backspace') press('back');
      else if (e.key === 'Enter' && onEnter) onEnter();
      else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', ',', '0', 'back'];
  return (
    <div className="grid grid-cols-3 gap-2 select-none" aria-label="Zahlenfeld">
      {keys.map(k => (
        <button key={k} type="button" disabled={disabled} onClick={() => press(k)}
          onContextMenu={e => { if (k === 'back') { e.preventDefault(); press('clear'); } }}
          aria-label={k === 'back' ? 'Löschen' : k === ',' ? 'Komma' : k}
          className={cx('min-h-[64px] md:min-h-[72px] rounded-xl text-3xl font-semibold transition-colors',
            'focus:outline-hidden focus-visible:ring-4 focus-visible:ring-blue-300 disabled:opacity-40',
            k === 'back' ? 'bg-gray-200 text-gray-700 active:bg-gray-300 flex items-center justify-center'
              : 'bg-white border border-gray-300 text-gray-900 shadow-xs active:bg-blue-50')}>
          {k === 'back' ? <Delete className="w-8 h-8" aria-hidden /> : k}
        </button>
      ))}
    </div>
  );
};

/** "1,3" (pad) → "1.3" (API). */
export const padToApi = (v: string) => (v.endsWith(',') ? v.slice(0, -1) : v).replace(',', '.') || '0';
/** "1.300" (API) → "1,3" (pad). */
export const apiToPad = (v: string | null | undefined) => {
  if (!v) return '';
  const [w, f = ''] = v.split('.');
  let frac = f;
  while (frac.endsWith('0')) frac = frac.slice(0, -1);
  return frac ? `${Number(w)},${frac}` : String(Number(w));
};
