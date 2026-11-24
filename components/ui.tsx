// Small shared UI building blocks for the competition workflow screens.
// Mobile first: touch targets are at least 48 px high, forms use full width on phones.
import React, { useEffect, useId, useRef } from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from 'lucide-react';

const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(' ');

// ---------------------------------------------------------------- buttons
type Variant = 'primary' | 'secondary' | 'danger' | 'success' | 'ghost';
type Size = 'sm' | 'md' | 'lg' | 'xl';

const VARIANT: Record<Variant, string> = {
  primary: 'bg-blue-700 text-white hover:bg-blue-800 active:bg-blue-900 disabled:bg-blue-300',
  secondary: 'bg-white text-gray-800 border border-gray-300 hover:bg-gray-50 active:bg-gray-100 disabled:text-gray-400',
  danger: 'bg-red-600 text-white hover:bg-red-700 active:bg-red-800 disabled:bg-red-300',
  success: 'bg-green-600 text-white hover:bg-green-700 active:bg-green-800 disabled:bg-green-300',
  ghost: 'bg-transparent text-blue-700 hover:bg-blue-50 active:bg-blue-100 disabled:text-gray-400',
};
const SIZE: Record<Size, string> = {
  sm: 'min-h-[40px] px-3 text-sm',
  md: 'min-h-[48px] px-4 text-base',
  lg: 'min-h-[56px] px-5 text-lg',
  xl: 'min-h-[72px] px-6 text-2xl',
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  busy?: boolean;
  block?: boolean;
  icon?: React.ReactNode;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary', size = 'md', busy = false, block = false, icon, className, children, disabled, type, ...rest
}) => (
  <button
    type={type ?? 'button'}
    disabled={disabled || busy}
    aria-busy={busy || undefined}
    className={cx(
      'inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-colors select-none',
      'focus:outline-hidden focus-visible:ring-4 focus-visible:ring-blue-300 disabled:cursor-not-allowed',
      VARIANT[variant], SIZE[size], block && 'w-full', className,
    )}
    {...rest}
  >
    {busy ? <Loader2 className="w-5 h-5 animate-spin" aria-hidden /> : icon}
    {children}
  </button>
);

// ---------------------------------------------------------------- form fields
export const Field: React.FC<{
  label: string; hint?: React.ReactNode; error?: string | null; children: (id: string) => React.ReactNode;
  className?: string;
}> = ({ label, hint, error, children, className }) => {
  const id = useId();
  return (
    <div className={cx('flex flex-col gap-1', className)}>
      <label htmlFor={id} className="text-sm font-medium text-gray-700">{label}</label>
      {children(id)}
      {error ? <p className="text-sm text-red-700">{error}</p> : hint ? <p className="text-sm text-gray-500">{hint}</p> : null}
    </div>
  );
};

const inputClass = 'w-full min-h-[48px] rounded-lg border border-gray-300 bg-white px-3 text-base text-gray-900 ' +
  'focus:border-blue-600 focus:outline-hidden focus:ring-2 focus:ring-blue-200 disabled:bg-gray-100';

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...rest }, ref) => <input ref={ref} className={cx(inputClass, className)} {...rest} />,
);
Input.displayName = 'Input';

export const Select: React.FC<React.SelectHTMLAttributes<HTMLSelectElement>> = ({ className, ...rest }) => (
  <select className={cx(inputClass, 'pr-8', className)} {...rest} />
);

export const Textarea: React.FC<React.TextareaHTMLAttributes<HTMLTextAreaElement>> = ({ className, ...rest }) => (
  <textarea className={cx(inputClass, 'py-2 min-h-[120px]', className)} {...rest} />
);

// ---------------------------------------------------------------- feedback
type Tone = 'info' | 'success' | 'warning' | 'error' | 'neutral';

const BADGE: Record<Tone, string> = {
  info: 'bg-blue-100 text-blue-800',
  success: 'bg-green-100 text-green-800',
  warning: 'bg-amber-100 text-amber-900',
  error: 'bg-red-100 text-red-800',
  neutral: 'bg-gray-100 text-gray-700',
};

export const Badge: React.FC<{ tone?: Tone; children: React.ReactNode; className?: string }> = ({
  tone = 'neutral', children, className,
}) => (
  <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap',
    BADGE[tone], className)}>{children}</span>
);

const ALERT: Record<Exclude<Tone, 'neutral'>, { box: string; icon: React.ReactNode }> = {
  info: { box: 'bg-blue-50 border-blue-200 text-blue-900', icon: <Info className="w-5 h-5 shrink-0" aria-hidden /> },
  success: { box: 'bg-green-50 border-green-200 text-green-900', icon: <CheckCircle2 className="w-5 h-5 shrink-0" aria-hidden /> },
  warning: { box: 'bg-amber-50 border-amber-300 text-amber-950', icon: <AlertTriangle className="w-5 h-5 shrink-0" aria-hidden /> },
  error: { box: 'bg-red-50 border-red-200 text-red-900', icon: <XCircle className="w-5 h-5 shrink-0" aria-hidden /> },
};

export const Alert: React.FC<{ tone?: Exclude<Tone, 'neutral'>; title?: string; children?: React.ReactNode;
  action?: React.ReactNode; className?: string }> = ({ tone = 'info', title, children, action, className }) => (
  <div role={tone === 'error' ? 'alert' : 'status'}
    className={cx('flex gap-3 rounded-lg border p-3', ALERT[tone].box, className)}>
    {ALERT[tone].icon}
    <div className="flex-1 min-w-0 text-sm">
      {title && <p className="font-semibold">{title}</p>}
      {children}
    </div>
    {action}
  </div>
);

export const Spinner: React.FC<{ label?: string }> = ({ label = 'Laden …' }) => (
  <div className="flex items-center justify-center gap-2 py-10 text-gray-500" role="status">
    <Loader2 className="w-6 h-6 animate-spin" aria-hidden />
    <span>{label}</span>
  </div>
);

export const EmptyState: React.FC<{ icon?: React.ReactNode; title: string; children?: React.ReactNode }> = ({
  icon, title, children,
}) => (
  <div className="flex flex-col items-center text-center gap-2 py-10 px-4 text-gray-500">
    {icon && <div className="text-gray-300">{icon}</div>}
    <p className="font-semibold text-gray-700">{title}</p>
    {children && <div className="text-sm max-w-md">{children}</div>}
  </div>
);

// ---------------------------------------------------------------- layout
export const Section: React.FC<{ title?: React.ReactNode; actions?: React.ReactNode; children: React.ReactNode;
  className?: string; flush?: boolean }> = ({ title, actions, children, className, flush }) => (
  <section className={cx('bg-white rounded-xl shadow-xs border border-gray-200', className)}>
    {(title || actions) && (
      <header className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-gray-100">
        {title && <h2 className="text-base md:text-lg font-semibold text-gray-900">{title}</h2>}
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </header>
    )}
    <div className={flush ? '' : 'p-4'}>{children}</div>
  </section>
);

/** Segmented control: few options, all visible, thumb-friendly. */
export function Segmented<T extends string | number>({ value, options, onChange, label, className }: {
  value: T; options: { value: T; label: React.ReactNode }[]; onChange: (v: T) => void; label: string;
  className?: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cx('flex rounded-lg bg-gray-100 p-1 gap-1', className)}>
      {options.map(o => (
        <button key={String(o.value)} type="button" role="radio" aria-checked={o.value === value}
          onClick={() => onChange(o.value)}
          className={cx('flex-1 min-h-[44px] rounded-md px-3 text-sm font-semibold transition-colors',
            'focus:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-400',
            o.value === value ? 'bg-white text-blue-800 shadow-sm' : 'text-gray-600 hover:text-gray-900')}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Dialog: a bottom sheet on phones, a centred dialog on larger screens (native <dialog>). */
export const Sheet: React.FC<{ open: boolean; title: string; onClose: () => void; children: React.ReactNode;
  footer?: React.ReactNode; wide?: boolean }> = ({ open, title, onClose, children, footer, wide }) => {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} onClose={onClose} onCancel={e => { e.preventDefault(); onClose(); }}
      className={cx('wk-sheet p-0 bg-white shadow-2xl w-full m-0 mt-auto rounded-t-2xl max-h-[92vh]',
        'md:m-auto md:rounded-2xl', wide ? 'md:max-w-3xl' : 'md:max-w-lg')}>
      {open && (
        <div className="flex flex-col max-h-[92vh]">
          <header className="flex items-center justify-between gap-2 px-4 py-3 border-b border-gray-100">
            <h2 className="text-lg font-semibold text-gray-900">{title}</h2>
            <button type="button" onClick={onClose} aria-label="Schließen"
              className="p-2 -mr-2 rounded-full text-gray-500 hover:bg-gray-100 focus:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-400">
              <X className="w-6 h-6" aria-hidden />
            </button>
          </header>
          <div className="overflow-y-auto px-4 py-4 flex-1">{children}</div>
          {footer && <footer className="px-4 py-3 border-t border-gray-100 flex flex-col-reverse sm:flex-row sm:justify-end gap-2 wk-safe-bottom">{footer}</footer>}
        </div>
      )}
    </dialog>
  );
};

/** Asks before something that cannot simply be undone. */
export const ConfirmSheet: React.FC<{ open: boolean; title: string; children: React.ReactNode; confirmLabel: string;
  onConfirm: () => void | Promise<void>; onClose: () => void; danger?: boolean; busy?: boolean }> = ({
  open, title, children, confirmLabel, onConfirm, onClose, danger, busy,
}) => (
  <Sheet open={open} title={title} onClose={onClose} footer={<>
    <Button variant="secondary" onClick={onClose}>Abbrechen</Button>
    <Button variant={danger ? 'danger' : 'primary'} busy={busy} onClick={() => void onConfirm()}>{confirmLabel}</Button>
  </>}>
    <div className="text-gray-700">{children}</div>
  </Sheet>
);

export const Stat: React.FC<{ label: string; value: React.ReactNode; tone?: Tone }> = ({ label, value, tone }) => (
  <div className="rounded-lg bg-gray-50 border border-gray-200 px-3 py-2">
    <p className="text-xs uppercase tracking-wide text-gray-500">{label}</p>
    <p className={cx('text-xl font-bold', tone === 'success' && 'text-green-700', tone === 'warning' && 'text-amber-700',
      tone === 'error' && 'text-red-700')}>{value}</p>
  </div>
);

export { cx };
