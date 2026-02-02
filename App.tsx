import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { Login } from './views/Login';
import { JudgeDashboard } from './views/JudgeDashboard';
import { Rankings } from './views/Rankings';
import { AdminDashboard } from './views/AdminDashboard';
import { UserRole } from './types';
import { getAuthRole } from './services/authService';

const App: React.FC = () => {
  const [role, setRole] = useState<UserRole | null>(null);
  const [currentView, setCurrentView] = useState<'dashboard' | 'rankings'>('dashboard');

  useEffect(() => {
    // Check if session exists (mock)
    const storedRole = localStorage.getItem('user_role') as UserRole | null;
    if (storedRole) {
      setRole(storedRole);
    }
  }, []);

  const handleLogin = (pin: string) => {
    const authRole = getAuthRole(pin);
    if (authRole) {
      setRole(authRole);
      localStorage.setItem('user_role', authRole);
    } else {
      alert("Ungültige PIN / Invalid PIN");
    }
  };

  const handleLogout = () => {
    setRole(null);
    localStorage.removeItem('user_role');
  };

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
        ) : (
          <>
            {role === UserRole.ADMIN && <AdminDashboard />}
            {role === UserRole.JUDGE && <JudgeDashboard />}
            {role === UserRole.COACH && <Rankings />} 
          </>
        )}
      </main>
      <footer className="bg-gray-800 text-gray-400 text-center p-4 text-xs">
        Turnwettkampf-Manager &copy; 2024 - Local Deployment
      </footer>
    </div>
  );
};

export default App;