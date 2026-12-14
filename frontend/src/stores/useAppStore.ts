import { create } from "zustand";
import type { EnhancementStatus, RelatedNoteItem, User } from "@/types";

export type ThemeMode = "light" | "dark";

interface AppState {
  token: string | null;
  user: User | null;
  theme: ThemeMode;
  leftSidebarOpen: boolean;
  rightPanelOpen: boolean;
  activeEnhancement: EnhancementStatus | null;
  relatedNotes: RelatedNoteItem[];
  setAuth: (token: string, user: User) => void;
  setUser: (user: User) => void;
  setActiveEnhancement: (status: EnhancementStatus | null) => void;
  setRelatedNotes: (notes: RelatedNoteItem[]) => void;
  clearAuth: () => void;
  toggleTheme: () => void;
  setTheme: (theme: ThemeMode) => void;
  toggleLeftSidebar: () => void;
  toggleRightPanel: () => void;
}

const initialTheme = (): ThemeMode => {
  if (typeof window !== "undefined") {
    const saved = window.localStorage.getItem("notepilot_theme");
    if (saved === "dark" || saved === "light") return saved;
  }
  return "light";
};

export const useAppStore = create<AppState>((set) => ({
  token:
    typeof window !== "undefined"
      ? window.sessionStorage.getItem("notepilot_session_jwt")
      : null,
  user: null,
  theme: initialTheme(),
  leftSidebarOpen: true,
  rightPanelOpen: true,
  activeEnhancement: null,
  relatedNotes: [],

  setAuth: (token, user) => {
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem("notepilot_session_jwt", token);
    }
    set({ token, user });
  },

  setUser: (user) => set({ user }),

  setActiveEnhancement: (activeEnhancement) => set({ activeEnhancement }),

  setRelatedNotes: (relatedNotes) => set({ relatedNotes }),

  clearAuth: () => {
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem("notepilot_session_jwt");
    }
    set({ token: null, user: null });
  },

  toggleTheme: () =>
    set((state) => {
      const next: ThemeMode = state.theme === "light" ? "dark" : "light";
      if (typeof window !== "undefined") {
        window.localStorage.setItem("notepilot_theme", next);
        document.documentElement.classList.toggle("dark", next === "dark");
      }
      return { theme: next };
    }),

  setTheme: (theme) => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem("notepilot_theme", theme);
      document.documentElement.classList.toggle("dark", theme === "dark");
    }
    set({ theme });
  },

  toggleLeftSidebar: () =>
    set((state) => ({ leftSidebarOpen: !state.leftSidebarOpen })),

  toggleRightPanel: () =>
    set((state) => ({ rightPanelOpen: !state.rightPanelOpen })),
}));
