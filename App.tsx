import React from 'react';
import { useRoute } from './services/router';
import { ToastProvider } from './components/Toast';
import { AuthProvider } from './context/AuthContext';
import { Start } from './views/Start';
import { JudgeApp } from './views/judge/JudgeApp';
import { ClubApp } from './views/club/ClubApp';
import { OfficeApp } from './views/office/OfficeApp';
import LegacyApp from './LegacyApp';

/**
 * Areas (hash routes):
 *   #/              start page: choose your role
 *   #/kampfrichter  judges: seat login with PIN/QR code, then the judge pad
 *   #/verein        clubs: registration via invite link
 *   #/buero         competition office: organiser, head judge, appeals, secretary
 *   #/liga          the earlier club-league screens (/api/)
 */
const App: React.FC = () => {
  const route = useRoute();
  const area = route.path[0] ?? '';
  return (
    <ToastProvider>
      {area === 'kampfrichter' ? <JudgeApp route={route} />
        : area === 'verein' ? <ClubApp route={route} />
          : area === 'buero' ? <OfficeApp route={route} />
            : area === 'liga' ? <AuthProvider><LegacyApp /></AuthProvider>
              : <Start />}
    </ToastProvider>
  );
};

export default App;
