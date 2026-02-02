import React, { useState } from 'react';
import { Lock } from 'lucide-react';

interface LoginProps {
  onLogin: (pin: string) => void;
}

export const Login: React.FC<LoginProps> = ({ onLogin }) => {
  const [pin, setPin] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onLogin(pin);
  };

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col justify-center items-center p-4">
      <div className="bg-white p-8 rounded-xl shadow-2xl w-full max-w-md text-center">
        <div className="bg-blue-600 w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-6">
          <Lock className="text-white w-8 h-8" />
        </div>
        <h1 className="text-2xl font-bold text-gray-800 mb-2">Turnwettkampf-Manager</h1>
        <p className="text-gray-500 mb-8">Bitte PIN eingeben / Enter PIN</p>
        
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="password"
            inputMode="numeric"
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            className="w-full text-center text-3xl tracking-widest py-3 border-2 border-gray-300 rounded-lg focus:outline-none focus:border-blue-500 transition-colors"
            placeholder="••••"
            maxLength={4}
            autoFocus
          />
          <button
            type="submit"
            className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-3 rounded-lg transition-colors"
          >
            Anmelden
          </button>
        </form>
        
        <div className="mt-8 text-xs text-gray-400">
          <p>Demo PINs:</p>
          <p>Admin: 9999 | Richter: 1234 | Trainer: 1111</p>
        </div>
      </div>
    </div>
  );
};