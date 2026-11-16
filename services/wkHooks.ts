// Hooks shared by the competition workflow screens: live events (WebSocket push + HTTP)
// and keeping screens awake.
import { useCallback, useEffect, useRef, useState } from 'react';
import { wk, WkError } from './wkApi';
import type { WkEvent } from '../types';

// ---------------------------------------------------------------- live push
// One WebSocket per competition, shared by every screen part that listens. It only says
// "the events cursor is now N"; the events themselves are fetched over HTTP, so a reconnect
// simply catches up. Without the socket (blocked proxy, server restart) the hook polls.
type PushListener = (cursor: number | null) => void;   // null = socket closed
interface Hub { ws: WebSocket | null; listeners: Set<PushListener>; delay: number; timer?: ReturnType<typeof setTimeout> }
const hubs = new Map<string, Hub>();

function socketUrl(cid: string): string {
  const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${scheme}//${location.host}/ws/v2/competitions/${encodeURIComponent(cid)}/events`;
}

function connect(cid: string, hub: Hub): void {
  let ws: WebSocket;
  try {
    ws = new WebSocket(socketUrl(cid));
  } catch {
    return;   // no WebSocket support: polling only
  }
  hub.ws = ws;
  ws.onopen = () => { hub.delay = 1000; };
  ws.onmessage = msg => {
    try {
      const { type, cursor } = JSON.parse(String(msg.data)) as { type?: string; cursor?: unknown };
      if (type === 'changed' && typeof cursor === 'number') hub.listeners.forEach(l => l(cursor));
    } catch {
      /* ignore malformed messages */
    }
  };
  ws.onclose = () => {
    if (hub.ws !== ws) return;
    hub.ws = null;
    hub.listeners.forEach(l => l(null));
    hub.timer = setTimeout(() => connect(cid, hub), hub.delay);
    hub.delay = Math.min(hub.delay * 2, 30_000);
  };
}

function subscribe(cid: string, listener: PushListener): () => void {
  let hub = hubs.get(cid);
  if (!hub) {
    hub = { ws: null, listeners: new Set(), delay: 1000 };
    hubs.set(cid, hub);
    connect(cid, hub);
  }
  const own = hub;
  own.listeners.add(listener);
  return () => {
    own.listeners.delete(listener);
    if (own.listeners.size > 0) return;
    clearTimeout(own.timer);
    const ws = own.ws;
    own.ws = null;      // closing on purpose: onclose sees a foreign socket and does not reconnect
    ws?.close();
    hubs.delete(cid);
  };
}

/**
 * Live events of a competition. ``onEvents`` gets every new batch; the hook reports whether
 * the server is reachable. Starts at "now" (older events are not replayed). Changes arrive
 * by WebSocket push; ``intervalMs`` is the polling interval while the socket is down.
 */
export function useLiveEvents(cid: string | null, intervalMs: number, onEvents: (events: WkEvent[]) => void): boolean {
  const [online, setOnline] = useState(true);
  const handler = useRef(onEvents);
  handler.current = onEvents;

  useEffect(() => {
    if (!cid) return;
    let cursor: number | null = null;
    let stopped = false;
    let pushing = false;          // socket open: poll only as a safety net
    let busy = false;
    let again = false;
    let timer: ReturnType<typeof setTimeout>;

    const schedule = () => {
      clearTimeout(timer);
      if (stopped) return;
      const every = pushing ? Math.max(intervalMs * 10, 30_000) : intervalMs;
      timer = setTimeout(() => void pull(), document.hidden ? every * 4 : every);
    };

    // Calls while a fetch runs are folded into one more round afterwards.
    const pull = async (): Promise<void> => {
      if (busy) { again = true; return; }
      busy = true;
      do {
        again = false;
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
      } while (again && !stopped);
      busy = false;
      schedule();
    };

    const unsubscribe = subscribe(cid, pushed => {
      if (stopped) return;
      const wasPushing = pushing;
      pushing = pushed !== null;
      if (pushed !== null) setOnline(true);
      // A hidden screen catches up when it becomes visible again (onVisible).
      if (pushed !== null && cursor !== null && pushed > cursor && !document.hidden) void pull();
      else if (pushing !== wasPushing && !busy) schedule();   // socket lost: back to fast polling
    });
    // A phone waking from standby may hold a dead socket: catch up right away.
    const onVisible = () => { if (!document.hidden) void pull(); };
    document.addEventListener('visibilitychange', onVisible);
    void pull();
    return () => {
      stopped = true;
      clearTimeout(timer);
      unsubscribe();
      document.removeEventListener('visibilitychange', onVisible);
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
