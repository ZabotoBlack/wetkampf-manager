import React, { Suspense, lazy } from 'react';
import { useRoute } from './services/router';
import { ToastProvider } from './components/Toast';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Spinner } from './components/ui';
import { Start } from './views/Start';

// Each area is its own chunk: a judge's phone loads the judge pad, not the office.
const JudgeApp = lazy(() => import('./views/judge/JudgeApp').then(m => ({ default: m.JudgeApp })));
const ClubApp = lazy(() => import('./views/club/ClubApp').then(m => ({ default: m.ClubApp })));
const OfficeApp = lazy(() => import('./views/office/OfficeApp').then(m => ({ default: m.OfficeApp })));

/**
 * Areas (hash routes):
 *   #/              start page: choose your role
 *   #/kampfrichter  judges: seat login with PIN/QR code, then the judge pad
 *   #/verein        clubs: registration via invite link
 *   #/buero         competition office: organiser, head judge, appeals, secretary
 */
const App: React.FC = () => {
  const route = useRoute();
  const area = route.path[0] ?? '';
  return (
    <ErrorBoundary>
      <ToastProvider>
        <Suspense fallback={<div className="min-h-screen bg-gray-100"><Spinner /></div>}>
          {area === 'kampfrichter' ? <JudgeApp route={route} />
            : area === 'verein' ? <ClubApp route={route} />
              : area === 'buero' ? <OfficeApp route={route} />
                : <Start />}
        </Suspense>
      </ToastProvider>
    </ErrorBoundary>
  );
};

export default App;
