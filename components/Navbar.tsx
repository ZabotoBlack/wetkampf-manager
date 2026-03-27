import React from 'react';
import { UserRole } from '../types';
import { Trophy, Users, LogOut, ClipboardList, Activity, Award } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

interface NavbarProps {
  role: UserRole;
  currentView: 'dashboard' | 'rankings' | 'startlist' | 'certificates';
  onNavigate: (view: 'dashboard' | 'rankings' | 'startlist' | 'certificates') => void;
  onLogout: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ role, currentView, onNavigate, onLogout }) => {
  const { hasPermission } = useAuth();
  
  return (
    <nav className="bg-blue-700 text-white shadow-lg">
      <div className="container mx-auto px-4 py-3 flex justify-between items-center">
        <div className="flex items-center space-x-2">
          <Activity className="w-6 h-6" />
          <span className="font-bold text-lg hidden md:block">Turnwettkampf-Manager</span>
          <span className="md:hidden font-bold">TWM</span>
        </div>
        
        <div className="flex items-center space-x-4">
          <div className="hidden md:flex space-x-1">
            <button 
              onClick={() => onNavigate('dashboard')}
              className={`px-3 py-2 rounded-md flex items-center space-x-1 ${currentView === 'dashboard' ? 'bg-blue-800' : 'hover:bg-blue-600'}`}
            >
              <ClipboardList className="w-4 h-4" />
              <span>
                {role === UserRole.ADMIN ? 'Verwaltung' : role === UserRole.JUDGE ? 'Wertung' : 'Übersicht'}
              </span>
            </button>
            <button 
              onClick={() => onNavigate('rankings')}
              className={`px-3 py-2 rounded-md flex items-center space-x-1 ${currentView === 'rankings' ? 'bg-blue-800' : 'hover:bg-blue-600'}`}
            >
              <Trophy className="w-4 h-4" />
              <span>Rangliste</span>
            </button>
            <button 
              onClick={() => onNavigate('startlist')}
              className={`px-3 py-2 rounded-md flex items-center space-x-1 ${currentView === 'startlist' ? 'bg-blue-800' : 'hover:bg-blue-600'}`}
            >
              <Users className="w-4 h-4" />
              <span>Startlisten</span>
            </button>
            {hasPermission('manage:competitions') && (
              <button 
                onClick={() => onNavigate('certificates')}
                className={`px-3 py-2 rounded-md flex items-center space-x-1 ${currentView === 'certificates' ? 'bg-blue-800' : 'hover:bg-blue-600'}`}
              >
                <Award className="w-4 h-4" />
                <span>Urkunden</span>
              </button>
            )}
          </div>

          <div className="flex items-center space-x-2 pl-4 border-l border-blue-500">
            <span className="text-sm font-light hidden sm:block">
              {role === UserRole.ADMIN ? 'Administrator' : role === UserRole.JUDGE ? 'Kampfrichter' : 'Trainer'}
            </span>
            <button onClick={onLogout} className="p-2 hover:bg-blue-600 rounded-full text-blue-200 hover:text-white" title="Abmelden">
              <LogOut className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>
      {/* Mobile Menu */}
      <div className="md:hidden flex justify-around bg-blue-800 py-2">
        <button 
          onClick={() => onNavigate('dashboard')}
          className={`flex flex-col items-center p-2 ${currentView === 'dashboard' ? 'text-white' : 'text-blue-300'}`}
        >
          <ClipboardList className="w-5 h-5" />
          <span className="text-xs mt-1">Eingabe</span>
        </button>
        <button 
          onClick={() => onNavigate('rankings')}
          className={`flex flex-col items-center p-2 ${currentView === 'rankings' ? 'text-white' : 'text-blue-300'}`}
        >
          <Trophy className="w-5 h-5" />
          <span className="text-xs mt-1">Rangliste</span>
        </button>
        <button 
          onClick={() => onNavigate('startlist')}
          className={`flex flex-col items-center p-2 ${currentView === 'startlist' ? 'text-white' : 'text-blue-300'}`}
        >
          <Users className="w-5 h-5" />
          <span className="text-xs mt-1">Startlisten</span>
        </button>
        {hasPermission('manage:competitions') && (
          <button 
            onClick={() => onNavigate('certificates')}
            className={`flex flex-col items-center p-2 ${currentView === 'certificates' ? 'text-white' : 'text-blue-300'}`}
          >
            <Award className="w-5 h-5" />
            <span className="text-xs mt-1">Urkunden</span>
          </button>
        )}
      </div>
    </nav>
  );
};