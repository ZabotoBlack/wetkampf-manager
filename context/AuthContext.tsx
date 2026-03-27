import React, { createContext, useState, useEffect, useContext } from 'react';
import { UserRole } from '../types';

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

const isPermissionContext = (value: unknown): value is PermissionContext => {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.role === 'string' &&
    (typeof candidate.club_id === 'number' || candidate.club_id === null) &&
    (typeof candidate.competition_id === 'number' || candidate.competition_id === null) &&
    (typeof candidate.apparatus === 'string' || candidate.apparatus === null) &&
    Array.isArray(candidate.permissions) &&
    candidate.permissions.every((entry) => typeof entry === 'string')
  );
};

const isAuthPayload = (value: unknown): value is User => {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.user_id === 'number' &&
    typeof candidate.username === 'string' &&
    Array.isArray(candidate.permissions) &&
    candidate.permissions.every((entry) => isPermissionContext(entry))
  );
};

interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  login: (username: string, pin: string) => Promise<boolean>;
  logout: () => void;
  hasPermission: (permission: string, apparatus?: string) => boolean;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [role, setRole] = useState<UserRole | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    checkAuth();
  }, []);

  const getCookieValue = (name: string): string | null => {
    const cookie = document.cookie
      .split('; ')
      .find((entry) => entry.startsWith(`${name}=`));
    return cookie ? decodeURIComponent(cookie.split('=')[1]) : null;
  };

  const checkAuth = async () => {
    try {
      let response = await fetch('/auth/me', {
        credentials: 'include'
      });

      if (response.status === 401) {
        const refreshResponse = await fetch('/auth/refresh', {
          method: 'POST',
          credentials: 'include'
        });

        if (refreshResponse.ok) {
          response = await fetch('/auth/me', {
            credentials: 'include'
          });
        }
      }

      if (response.ok) {
        const data = await response.json();
        if (!isAuthPayload(data)) {
          throw new Error('Invalid auth payload');
        }

        setUser({
          user_id: data.user_id,
          username: data.username,
          permissions: data.permissions
        });
        
        // Determine primary role for UI purposes
        if (data.permissions.some((p: any) => p.role === 'ADMIN')) {
          setRole(UserRole.ADMIN);
        } else if (data.permissions.some((p: any) => p.role === 'JUDGE')) {
          setRole(UserRole.JUDGE);
        } else if (data.permissions.some((p: any) => p.role === 'COACH')) {
          setRole(UserRole.COACH);
        }
      } else {
        logout();
      }
    } catch (error) {
      console.error("Auth check failed:", error);
      logout();
    } finally {
      setIsLoading(false);
    }
  };

  const login = async (username: string, pin: string): Promise<boolean> => {
    try {
      const response = await fetch('/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        credentials: 'include',
        body: JSON.stringify({ username, pin })
      });

      if (response.ok) {
        const data = await response.json();
        if (!isAuthPayload(data)) {
          return false;
        }

        setUser({
          user_id: data.user_id,
          username: data.username,
          permissions: data.permissions
        });

        // Determine primary role
        if (data.permissions.some((p: any) => p.role === 'ADMIN')) {
          setRole(UserRole.ADMIN);
        } else if (data.permissions.some((p: any) => p.role === 'JUDGE')) {
          setRole(UserRole.JUDGE);
        } else if (data.permissions.some((p: any) => p.role === 'COACH')) {
          setRole(UserRole.COACH);
        }
        return true;
      }
      return false;
    } catch (error) {
      console.error("Login failed:", error);
      return false;
    }
  };

  const logout = () => {
    const csrfToken = getCookieValue('csrf_token');
    fetch('/auth/logout', {
      method: 'POST',
      credentials: 'include',
      headers: csrfToken ? { 'X-CSRF-Token': csrfToken } : undefined
    }).catch(() => {
      // Ignore logout transport failures; local session is still cleared.
    });

    setUser(null);
    setRole(null);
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
