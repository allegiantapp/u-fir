import { createContext, useContext, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, getToken, setToken, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (username: string) => Promise<void>;
  logout: () => void;
  can: (perm: string) => boolean;
}

const Ctx = createContext<AuthState>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api.get<User>("/me"),
    enabled: !!getToken(),
    retry: false,
  });
  // Holds the user returned by sign-in, so the app re-renders at once instead of waiting on the query cache.
  const [signedIn, setSignedIn] = useState<User | null>(null);
  const user = getToken() ? me.data ?? signedIn : null;
  const value: AuthState = {
    user,
    loading: !!getToken() && !user && me.isLoading,
    async login(username) {
      const r = await api.post<{ token: string; user: User }>("/auth/login", { username });
      setToken(r.token);
      qc.clear();
      qc.setQueryData(["me"], r.user);
      setSignedIn(r.user);
    },
    logout() {
      setToken(null);
      qc.clear();
      location.assign("/login");
    },
    can: (perm) => !!user?.permissions.includes(perm),
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
