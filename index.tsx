import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

// After an update the old chunk files are gone: a page that is still open reloads once to
// get the new ones (not again within a minute, so a missing file cannot cause a loop).
window.addEventListener('vite:preloadError', event => {
  const key = 'wk-reloaded-at';
  let last = 0;
  try { last = Number(sessionStorage.getItem(key)) || 0; } catch { /* storage blocked */ }
  if (Date.now() - last < 60_000) return;     // the ErrorBoundary shows its reload button
  try { sessionStorage.setItem(key, String(Date.now())); } catch { /* storage blocked */ }
  event.preventDefault();
  window.location.reload();
});

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('Could not find root element to mount to');
}

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
