import React, { createContext, useState, useEffect, useContext } from 'react';
import { UserRole } from '../types';
import { api, ensureCsrf } from '../services/apiClient';

interface PermissionContext {
  role: string;
  club_id: number | null;
  competition_id: number | null;
  apparatus: string | null;
  permissions: string[];
}

interface User {
  user_id: number;
  username: string;
  permissions: PermissionContext[];
}

interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  login: (pin: string) => Promise<boolean>;
  logout: () => Promise<void>;
  hasPermission: (permission: string, apparatus?: string) => boolean;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const deriveRole = (perms: PermissionContext[]): UserRole | null => {
  if (perms.some(p => p.role === 'ADMIN')) return UserRole.ADMIN;
  if (perms.some(p => p.role === 'JUDGE')) return UserRole.JUDGE;
  if (perms.some(p => p.role === 'COACH')) return UserRole.COACH;
  return null;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [role, setRole] = useState<UserRole | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        await ensureCsrf();
        const response = await api('/api/auth/me');
        if (response.ok) {
          const data = await response.json();
          setUser(data);
          setRole(deriveRole(data.permissions));
        }
      } catch (err) {
        console.error('Auth check failed:', err);
      } finally {
        setIsLoading(false);
      }
    })();
  }, []);

  const login = async (pin: string): Promise<boolean> => {
    await ensureCsrf();
    const response = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ pin }),
    });
    if (!response.ok) return false;
    const data = await response.json();
    setUser(data);
    setRole(deriveRole(data.permissions));
    return true;
  };

  const logout = async (): Promise<void> => {
    try {
      await api('/api/auth/logout', { method: 'POST' });
    } finally {
      setUser(null);
      setRole(null);
    }
  };

  const hasPermission = (permission: string, apparatus?: string): boolean => {
    if (!user) return false;
    for (const ctx of user.permissions) {
      if (ctx.permissions.includes(permission)) {
        if (!apparatus || !ctx.apparatus || ctx.apparatus === apparatus) {
          return true;
        }
      }
    }
    return false;
  };

  return (
    <AuthContext.Provider value={{ user, role, login, logout, hasPermission, isLoading }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
