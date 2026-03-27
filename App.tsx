import React, { useState } from 'react';
import { Navbar } from './components/Navbar';
import { Login } from './views/Login';
import { JudgeDashboard } from './views/JudgeDashboard';
import { Rankings } from './views/Rankings';
import { AdminDashboard } from './views/AdminDashboard';
import { CoachDashboard } from './views/CoachDashboard';
import { StartList } from './views/StartList';
import { Certificates } from './views/Certificates';
import { UserRole } from './types';
import { useAuth } from './context/AuthContext';

const App: React.FC = () => {
  const { role, login, logout, isLoading } = useAuth();
  const [currentView, setCurrentView] = useState<'dashboard' | 'rankings' | 'startlist' | 'certificates'>('dashboard');

  const handleLogin = async (username: string, pin: string) => {
    const success = await login(username, pin);
    if (!success) {
      alert("Anmeldung fehlgeschlagen.");
    }
  };

  const handleLogout = () => {
    logout();
  };

  if (isLoading) {
    return <div className="min-h-screen flex items-center justify-center">Laden...</div>;
  }

  if (!role) {
    return <Login onLogin={handleLogin} />;
  }

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar 
        role={role} 
        onLogout={handleLogout} 
        currentView={currentView}
        onNavigate={setCurrentView}
      />
      <main className="flex-grow container mx-auto p-4 md:p-6">
        {currentView === 'rankings' ? (
          <Rankings />
        ) : currentView === 'startlist' ? (
          <StartList />
        ) : currentView === 'certificates' ? (
          <Certificates />
        ) : (
          <>
            {role === UserRole.ADMIN && <AdminDashboard />}
            {role === UserRole.JUDGE && <JudgeDashboard />}
            {role === UserRole.COACH && <CoachDashboard />} 
          </>
        )}
      </main>
      <footer className="bg-gray-800 text-gray-400 text-center p-4 text-xs">
        Turnwettkampf-Manager &copy; 2026 - Local Deployment
      </footer>
    </div>
  );
};

export default App;