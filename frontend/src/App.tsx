import { lazy, Suspense, useEffect } from "react";
import { Routes, Route, Navigate, Outlet } from "react-router-dom";
import { useAuthStore } from "@/store/auth";
import { useModuleStore } from "@/store/modules";
import Login from "@/core/auth/Login";
import Register from "@/core/auth/Register";
import AdminRoute from "@/core/auth/AdminRoute";
import PremiumRoute from "@/core/auth/PremiumRoute";
import Shell from "@/core/layout/Shell";
import CookieBanner from "@/shared/components/CookieBanner";
import CosmicQueriesPage from "@/modules/cosmic-queries/CosmicQueriesPage";
import DiscoveryEnginePage from "@/modules/discovery-engine/DiscoveryEnginePage";
import LaunchRiskPage from "@/modules/launch-risk/LaunchRiskPage";
import Globe3DPage from "@/modules/globe-3d/Globe3DPage";

const AdminPage = lazy(() => import("@/core/admin/AdminPage"));
const SettingsPage = lazy(() => import("@/core/settings/SettingsPage"));
const PrivacyPage = lazy(() => import("@/core/legal/PrivacyPage"));
const TermsPage = lazy(() => import("@/core/legal/TermsPage"));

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
  const user = useAuthStore((s) => s.user);
  const syncFromUser = useModuleStore((s) => s.syncFromUser);

  useEffect(() => {
    if (user?.role) {
      syncFromUser(user.role);
    }
  }, [user?.role, syncFromUser]);

  return <Shell />;
}

export default function App() {
  return (
    <>
    <CookieBanner />
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/privacy" element={<Suspense fallback={null}><PrivacyPage /></Suspense>} />
      <Route path="/terms" element={<Suspense fallback={null}><TermsPage /></Suspense>} />
      <Route element={<ProtectedRoute />}>
        <Route element={<ShellWrapper />}>
          <Route path="/modules/cosmic-queries" element={<CosmicQueriesPage />} />
          <Route path="/modules/discovery-engine" element={<DiscoveryEnginePage />} />
          <Route
            path="/modules/launch-risk"
            element={
              <PremiumRoute moduleName="Launch Risk">
                <LaunchRiskPage />
              </PremiumRoute>
            }
          />
          <Route
            path="/modules/globe-3d"
            element={
              <PremiumRoute moduleName="Globe 3D">
                <Globe3DPage />
              </PremiumRoute>
            }
          />
          <Route
            path="/settings"
            element={
              <Suspense fallback={null}>
                <SettingsPage />
              </Suspense>
            }
          />
          <Route
            path="/admin"
            element={
              <AdminRoute>
                <Suspense fallback={null}>
                  <AdminPage />
                </Suspense>
              </AdminRoute>
            }
          />
          <Route path="/" element={<Navigate to="/modules/cosmic-queries" replace />} />
        </Route>
      </Route>
    </Routes>
    </>
  );
}
