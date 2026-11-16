// Minimal hash router: "#/buero/lkm-2026/meldungen?x=1" → path ["buero", "lkm-2026", "meldungen"].
// Hash routes need no server configuration, and secrets in links (invite tokens, seat PINs)
// stay in the browser: the part after "#" is never sent to the server or written to its logs.
import { useEffect, useState } from 'react';

export interface Route {
  path: string[];
  query: URLSearchParams;
}

function parse(): Route {
  const hash = window.location.hash.replace(/^#\/?/, '');
  const [p, query = ''] = hash.split('?');
  return { path: p.split('/').filter(Boolean).map(decodeURIComponent), query: new URLSearchParams(query) };
}

export function navigate(to: string, replace = false): void {
  const target = `#${to.startsWith('/') ? to : `/${to}`}`;
  if (replace) {
    window.history.replaceState(null, '', target);
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = target;
  }
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(parse);
  useEffect(() => {
    const onChange = () => {
      setRoute(parse());
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return route;
}

/** Absolute link to a hash route on this server (for QR codes and invite links). */
export const absoluteLink = (route: string) =>
  `${window.location.origin}${window.location.pathname}#${route.startsWith('/') ? route : `/${route}`}`;
