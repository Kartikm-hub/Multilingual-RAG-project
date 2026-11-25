/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useState } from "react";

const AuthContext = createContext(null);

const AUTH_USER_KEY = "multirag_auth_user_v1";

const DEFAULT_DEMO_USER = {
  name: "Dr. Ananya Sharma",
  email: "asharma@multirag.ai",
  role: "Lead Research Scientist",
  organization: "Center for Multilingual NLP",
  initials: "AS",
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const stored = localStorage.getItem(AUTH_USER_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
    } catch {
      // ignore
    }
    return DEFAULT_DEMO_USER;
  });

  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return Boolean(localStorage.getItem(AUTH_USER_KEY) || true);
  });

  // Flag indicating backend does not currently have native auth endpoints
  const isDemoMode = true;

  const login = async ({ email, password, rememberMe = true }) => {
    // Validate inputs cleanly
    if (!email || !email.includes("@")) {
      throw new Error("Please enter a valid academic or professional email.");
    }
    if (!password || password.length < 6) {
      throw new Error("Password must be at least 6 characters long.");
    }

    // In demo mode: create profile object without storing passwords
    const namePart = email.split("@")[0].replace(/[._-]/g, " ");
    const formattedName = namePart
      .split(" ")
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(" ");

    const initials =
      formattedName
        .split(" ")
        .map((w) => w.charAt(0))
        .slice(0, 2)
        .join("")
        .toUpperCase() || "RA";

    const authenticatedUser = {
      name: formattedName || "Research Fellow",
      email,
      role: "Multilingual Intelligence Analyst",
      organization: "Research Workspace",
      initials,
    };

    setUser(authenticatedUser);
    setIsAuthenticated(true);

    if (rememberMe) {
      try {
        localStorage.setItem(AUTH_USER_KEY, JSON.stringify(authenticatedUser));
      } catch {
        // ignore
      }
    }

    return authenticatedUser;
  };

  const register = async ({
    name,
    email,
    password,
    confirmPassword,
    rememberMe = true,
  }) => {
    if (!name || name.trim().length < 2) {
      throw new Error("Please enter your full name.");
    }
    if (!email || !email.includes("@")) {
      throw new Error("Please enter a valid email address.");
    }
    if (!password || password.length < 8) {
      throw new Error("Password must be at least 8 characters.");
    }
    if (password !== confirmPassword) {
      throw new Error("Passwords do not match.");
    }

    const initials =
      name
        .trim()
        .split(" ")
        .map((w) => w.charAt(0))
        .slice(0, 2)
        .join("")
        .toUpperCase() || "RA";

    const newUser = {
      name: name.trim(),
      email: email.trim().toLowerCase(),
      role: "AI Research Scholar",
      organization: "Multilingual Intelligence Lab",
      initials,
    };

    setUser(newUser);
    setIsAuthenticated(true);

    if (rememberMe) {
      try {
        localStorage.setItem(AUTH_USER_KEY, JSON.stringify(newUser));
      } catch {
        // ignore
      }
    }

    return newUser;
  };

  const logout = () => {
    localStorage.removeItem(AUTH_USER_KEY);
    setIsAuthenticated(false);
  };

  const bypassToDemo = () => {
    setUser(DEFAULT_DEMO_USER);
    setIsAuthenticated(true);
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(DEFAULT_DEMO_USER));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        isDemoMode,
        login,
        register,
        logout,
        bypassToDemo,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
