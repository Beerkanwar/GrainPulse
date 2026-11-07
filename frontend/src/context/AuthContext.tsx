import React, { createContext, useContext, useState, useEffect } from 'react';

export interface UserRole {
  id: string;
  name: string;
  description?: string;
}

export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  plant_code: string;
  is_active: boolean;
  is_superuser: boolean;
  roles: UserRole[];
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (token: string, user: User) => void;
  logout: () => void;
  hasRole: (roleName: string) => boolean;
  hasAnyRole: (roleNames: string[]) => boolean;
  isAuthenticated: boolean;
  selectedPeriod: string;
  setSelectedPeriod: (period: string) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(() => {
    try {
      const saved = localStorage.getItem('grainpulse_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      localStorage.removeItem('grainpulse_user');
      localStorage.removeItem('grainpulse_token');
      return null;
    }
  });
  const [token, setToken] = useState<string | null>(() => {
    return localStorage.getItem('grainpulse_token');
  });
  const [selectedPeriod, setSelectedPeriod] = useState<string>('last_30_days');

  const login = (newToken: string, newUser: User) => {
    setToken(newToken);
    setUser(newUser);
    localStorage.setItem('grainpulse_token', newToken);
    localStorage.setItem('grainpulse_user', JSON.stringify(newUser));
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    localStorage.removeItem('grainpulse_token');
    localStorage.removeItem('grainpulse_user');
    window.location.href = '/login';
  };

  const hasRole = (roleName: string): boolean => {
    if (!user) return false;
    if (user.is_superuser) return true;
    return user.roles.some((r) => r.name.toLowerCase() === roleName.toLowerCase());
  };

  const hasAnyRole = (roleNames: string[]): boolean => {
    if (!user) return false;
    if (user.is_superuser) return true;
    return roleNames.some((rName) => hasRole(rName));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        login,
        logout,
        hasRole,
        hasAnyRole,
        isAuthenticated: !!token && !!user,
        selectedPeriod,
        setSelectedPeriod,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
