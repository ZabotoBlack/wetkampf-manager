// Hooks shared by the competition workflow screens: live events and keeping screens awake.
import { useCallback, useEffect, useRef, useState } from 'react';
import { wk, WkError } from './wkApi';
import type { WkEvent } from '../types';

/**
 * Polls the live events of a competition. ``onEvents`` gets every new batch; the hook
 * reports whether the server is reachable. Starts at "now" (older events are not replayed).
 */
export function useLiveEvents(cid: string | null, intervalMs: number, onEvents: (events: WkEvent[]) => void): boolean {
  const [online, setOnline] = useState(true);
  const handler = useRef(onEvents);
  handler.current = onEvents;

  useEffect(() => {
    if (!cid) return;
    let cursor: number | null = null;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;

    const tick = async () => {
      try {
        if (cursor === null) {
          cursor = await wk.latestCursor(cid);
        } else {
          const batch = await wk.events(cid, cursor);
          cursor = batch.cursor;
          if (batch.events.length && !stopped) handler.current(batch.events);
        }
        if (!stopped) setOnline(true);
      } catch (err) {
        if (!stopped) setOnline(!(err instanceof WkError && err.offline));
      }
      if (!stopped) timer = setTimeout(tick, document.hidden ? intervalMs * 4 : intervalMs);
    };
    void tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [cid, intervalMs]);

  return online;
}

/** Keeps the screen on while a judge screen is open (where the browser supports it). */
export function useWakeLock(active: boolean): void {
  useEffect(() => {
    if (!active || !('wakeLock' in navigator)) return;
    let lock: WakeLockSentinel | null = null;
    let released = false;
    const acquire = async () => {
      try {
        lock = await navigator.wakeLock.request('screen');
      } catch {
        lock = null;   // not allowed (battery saver, no HTTPS): the screen may dim
      }
    };
    const onVisible = () => {
      if (!document.hidden && !released) void acquire();
    };
    void acquire();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      released = true;
      document.removeEventListener('visibilitychange', onVisible);
      void lock?.release();
    };
  }, [active]);
}

/** Loads data, with reload and error state. ``deps`` change → reload. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]): {
  data: T | null; error: string | null; loading: boolean; reload: () => Promise<void>; setData: (d: T) => void;
} {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const loader = useRef(load);
  loader.current = load;

  const reload = useCallback(async () => {
    try {
      const value = await loader.current();
      setData(value);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    void reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error, loading, reload, setData };
}
