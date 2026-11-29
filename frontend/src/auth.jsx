import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const refresh = useCallback(async () => {
    if (!getToken()) { setUser(null); setReady(true); return; }
    try { setUser(await api("/auth/me")); } catch { setToken(null); setUser(null); } finally { setReady(true); }
  }, []);
  useEffect(() => { refresh(); }, [refresh]);
  const login = async (username, password) => {
    const { token } = await api("/auth/login", { method: "POST", body: { username, password } });
    setToken(token);
    await refresh();
  };
  const logout = () => { setToken(null); setUser(null); };
  return <AuthCtx.Provider value={{ user, ready, login, logout, refresh }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);

// What each kind of user can see in the sidebar
export function can(user, feature) {
  if (!user) return false;
  const t = user.role === "INSPECTOR" ? "INSPECTOR" : user.org_type;
  const map = {
    medicines: ["MANUFACTURER", "INSPECTOR", "DISTRIBUTOR", "PHARMACY"],
    batches: ["MANUFACTURER", "INSPECTOR", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC"],
    inventory: ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"],
    transfers: ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"],
    expiry: ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"],
    donations: ["PHARMACY", "DISTRIBUTOR", "NGO_CLINIC", "INSPECTOR"],
    prescriptions: ["PHARMACY", "NGO_CLINIC", "INSPECTOR"],
    counterfeit: ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"],
    orgs: ["INSPECTOR"],
    audit: ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"],
  };
  return (map[feature] || []).includes(t);
}
