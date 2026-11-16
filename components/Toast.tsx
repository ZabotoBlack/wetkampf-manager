import React, { createContext, useCallback, useContext, useRef, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';

type Tone = 'success' | 'error';
interface ToastItem { id: number; text: string; tone: Tone }

const ToastContext = createContext<(text: string, tone?: Tone) => void>(() => undefined);

/** Short confirmations ("Gespeichert") at the bottom of the screen, announced to screen readers. */
export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const show = useCallback((text: string, tone: Tone = 'success') => {
    const id = next.current++;
    setItems(list => [...list.slice(-2), { id, text, tone }]);
    setTimeout(() => setItems(list => list.filter(t => t.id !== id)), tone === 'error' ? 6000 : 3000);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div aria-live="polite" className="fixed inset-x-0 bottom-20 md:bottom-6 z-50 flex flex-col items-center gap-2 px-4 pointer-events-none print:hidden">
        {items.map(t => (
          <div key={t.id} className={`pointer-events-auto flex items-center gap-2 rounded-full px-4 py-3 shadow-lg text-white text-sm font-medium max-w-md ${t.tone === 'error' ? 'bg-red-700' : 'bg-gray-900'}`}>
            {t.tone === 'error' ? <XCircle className="w-5 h-5 shrink-0" aria-hidden /> : <CheckCircle2 className="w-5 h-5 shrink-0 text-green-400" aria-hidden />}
            <span>{t.text}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export const useToast = () => useContext(ToastContext);
