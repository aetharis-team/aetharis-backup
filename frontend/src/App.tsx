import { useEffect } from "react";
import { Routes, Route, Navigate, Outlet } from "react-router-dom";
import { useAuthStore } from "@/store/auth";
import Login from "@/core/auth/Login";
import Register from "@/core/auth/Register";
import Shell from "@/core/layout/Shell";
import CosmicQueriesPage from "@/modules/cosmic-queries/CosmicQueriesPage";
import DiscoveryEnginePage from "@/modules/discovery-engine/DiscoveryEnginePage";
import LaunchRiskPage from "@/modules/launch-risk/LaunchRiskPage";
import Globe3DPage from "@/modules/globe-3d/Globe3DPage";

function ProtectedRoute() {
  const tokens = useAuthStore((s) => s.tokens);
  const user = useAuthStore((s) => s.user);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const fetchUser = useAuthStore((s) => s.fetchUser);

  useEffect(() => {
    if (tokens && !user) {
      fetchUser();
    }
  }, [tokens, user, fetchUser]);

  if (!tokens) {
    return <Navigate to="/login" replace />;
  }

  if (!isAuthenticated) {
    return null; // Loading user
  }

  return <Outlet />;
}

function ShellWrapper() {
  return <Shell />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<ShellWrapper />}>
          <Route path="/modules/cosmic-queries" element={<CosmicQueriesPage />} />
          <Route path="/modules/discovery-engine" element={<DiscoveryEnginePage />} />
          <Route path="/modules/launch-risk" element={<LaunchRiskPage />} />
          <Route path="/modules/globe-3d" element={<Globe3DPage />} />
          <Route path="/" element={<Navigate to="/modules/cosmic-queries" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}
