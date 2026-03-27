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

interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  token: string | null;
  login: (pin: string) => Promise<boolean>;
  logout: () => void;
  hasPermission: (permission: string, apparatus?: string) => boolean;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [role, setRole] = useState<UserRole | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const storedToken = localStorage.getItem('jwt_token');
    if (storedToken) {
      setToken(storedToken);
      checkAuth(storedToken);
    } else {
      setIsLoading(false);
    }
  }, []);

  const checkAuth = async (jwtToken: string) => {
    try {
      const response = await fetch('/auth/me', {
        headers: {
          'Authorization': `Bearer ${jwtToken}`
        }
      });
      if (response.ok) {
        const data = await response.json();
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

  const login = async (pin: string): Promise<boolean> => {
    try {
      const response = await fetch('/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ pin })
      });

      if (response.ok) {
        const data = await response.json();
        setToken(data.access_token);
        localStorage.setItem('jwt_token', data.access_token);
        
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
    setUser(null);
    setRole(null);
    setToken(null);
    localStorage.removeItem('jwt_token');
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
    <AuthContext.Provider value={{ user, role, token, login, logout, hasPermission, isLoading }}>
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
