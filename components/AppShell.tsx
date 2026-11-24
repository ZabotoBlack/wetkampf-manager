import React from 'react';
import { Activity, LogOut, WifiOff } from 'lucide-react';
import { cx } from './ui';

export interface NavItem<K extends string> {
  key: K;
  label: string;
  icon: React.ReactNode;
}

/**
 * Frame of the workflow screens: a compact header, tabs at the top on tablets and larger,
 * a bottom tab bar on phones (reachable with the thumb).
 */
export function AppShell<K extends string>({ title, subtitle, nav, active, onNavigate, onLogout, offline, children,
  headerExtra }: {
  title: string; subtitle?: string; nav?: NavItem<K>[]; active?: K; onNavigate?: (key: K) => void;
  onLogout?: () => void; offline?: boolean; children: React.ReactNode; headerExtra?: React.ReactNode;
}) {
  const hasNav = !!nav && nav.length > 1;
  return (
    <div className={cx('min-h-screen flex flex-col bg-gray-100', hasNav && 'pb-[calc(68px+env(safe-area-inset-bottom))] md:pb-0')}>
      <header className="bg-blue-700 text-white shadow-sm print:hidden sticky top-0 z-30">
        <div className="max-w-6xl mx-auto px-4 py-2 flex items-center gap-3 min-h-[56px]">
          <a href="#/" className="shrink-0 rounded-md p-1 -ml-1 focus:outline-hidden focus-visible:ring-2 focus-visible:ring-white" aria-label="Startseite">
            <Activity className="w-6 h-6" aria-hidden />
          </a>
          <div className="min-w-0 flex-1">
            <p className="font-semibold leading-tight truncate">{title}</p>
            {subtitle && <p className="text-xs text-blue-100 leading-tight truncate">{subtitle}</p>}
          </div>
          {headerExtra}
          {onLogout && (
            <button type="button" onClick={onLogout} className="flex items-center gap-1 rounded-lg px-2 py-2 text-blue-100 hover:bg-blue-600 hover:text-white focus:outline-hidden focus-visible:ring-2 focus-visible:ring-white">
              <LogOut className="w-5 h-5" aria-hidden />
              <span className="hidden sm:inline text-sm">Abmelden</span>
            </button>
          )}
        </div>
        {hasNav && (
          <nav aria-label="Bereiche" className="hidden md:block bg-blue-800">
            <div className="max-w-6xl mx-auto px-2 flex gap-1 overflow-x-auto">
              {nav!.map(item => (
                <button key={item.key} type="button" onClick={() => onNavigate?.(item.key)}
                  aria-current={item.key === active ? 'page' : undefined}
                  className={cx('flex items-center gap-2 px-3 py-3 text-sm font-medium border-b-4 whitespace-nowrap',
                    'focus:outline-hidden focus-visible:bg-blue-700',
                    item.key === active ? 'border-white text-white' : 'border-transparent text-blue-200 hover:text-white')}>
                  {item.icon}{item.label}
                </button>
              ))}
            </div>
          </nav>
        )}
      </header>
      {offline && (
        <div role="alert" className="bg-amber-500 text-amber-950 text-sm font-medium print:hidden">
          <div className="max-w-6xl mx-auto px-4 py-2 flex items-center gap-2">
            <WifiOff className="w-4 h-4" aria-hidden /> Keine Verbindung zum Server – Eingaben werden gesendet, sobald das WLAN wieder da ist.
          </div>
        </div>
      )}
      <main className="flex-1 w-full max-w-6xl mx-auto px-4 py-4 md:py-6">{children}</main>
      {hasNav && (
        <nav aria-label="Bereiche" className="md:hidden fixed bottom-0 inset-x-0 z-30 bg-white border-t border-gray-200 shadow-[0_-2px_8px_rgba(0,0,0,0.06)] print:hidden wk-safe-bottom">
          <div className="flex overflow-x-auto">
            {nav!.map(item => (
              <button key={item.key} type="button" onClick={() => onNavigate?.(item.key)}
                aria-current={item.key === active ? 'page' : undefined}
                className={cx('flex-1 min-w-0 px-0.5 flex flex-col items-center justify-center gap-0.5 py-2 min-h-[64px] text-[11px] font-medium',
                  'focus:outline-hidden focus-visible:bg-blue-50',
                  item.key === active ? 'text-blue-700' : 'text-gray-500')}>
                {item.icon}
                <span className="leading-tight text-center">{item.label}</span>
              </button>
            ))}
          </div>
        </nav>
      )}
    </div>
  );
}
