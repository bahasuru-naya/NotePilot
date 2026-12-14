import React, { useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
} from "react-router-dom";
import { authApi } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { MainLayout } from "@/layouts/MainLayout";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { NotesPage } from "@/pages/NotesPage";
import { KnowledgeGraphPage } from "@/pages/KnowledgeGraphPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { TasksPage } from "@/pages/TasksPage";
import { FlashcardsPage } from "@/pages/FlashcardsPage";
import { SettingsPage } from "@/pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { token, user, setUser } = useAppStore();

  useEffect(() => {
    if (token && !user) {
      authApi
        .me()
        .then(setUser)
        .catch(() => {
          // Handled by api.ts 401 handler
        });
    }
  }, [token, user, setUser]);

  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <MainLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="notes" element={<NotesPage />} />
        <Route path="graph" element={<KnowledgeGraphPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="tasks" element={<TasksPage />} />
        <Route path="flashcards" element={<FlashcardsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  const theme = useAppStore((s) => s.theme);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
