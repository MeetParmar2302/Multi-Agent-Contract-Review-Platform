import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("cra_user");
    return raw ? JSON.parse(raw) : null;
  });

  const persist = (u) => {
    setUser(u);
    if (u) localStorage.setItem("cra_user", JSON.stringify(u));
    else localStorage.removeItem("cra_user");
  };

  const login = async (email, password) => {
    const data = await api("/api/auth/login", { method: "POST", body: { email, password } });
    setToken(data.access_token);
    persist({
      company_name: data.company_name,
      company_id: data.company_id,
      template_status: data.template_status,
      email,
    });
    return data;
  };

  const signup = async (company_name, email, password) => {
    const data = await api("/api/auth/signup", {
      method: "POST",
      body: { company_name, email, password },
    });
    setToken(data.access_token);
    persist({
      company_name: data.company_name,
      company_id: data.company_id,
      template_status: data.template_status,
      email,
    });
    return data;
  };

  const logout = () => {
    setToken(null);
    persist(null);
  };

  const refreshTemplateStatus = (status) =>
    persist({ ...user, template_status: status });

  useEffect(() => {
    if (user && !getToken()) logout();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, login, signup, logout, refreshTemplateStatus, isAuthed: !!user }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
