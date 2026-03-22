import { lazy, Suspense, useEffect } from "react";
import { Routes, Route, Navigate, Outlet } from "react-router";
import { Toaster } from "sonner";
import { useAuthStore } from "@/store/auth";
import { useModuleStore } from "@/store/modules";
import Login from "@/core/auth/Login";
import Register from "@/core/auth/Register";
import AdminRoute from "@/core/auth/AdminRoute";
import PremiumRoute from "@/core/auth/PremiumRoute";
import Shell from "@/core/layout/Shell";
import CookieBanner from "@/shared/components/CookieBanner";
import ErrorBoundary from "@/shared/components/ErrorBoundary";
const CosmicQueriesPage = lazy(() => import("@/modules/cosmic-queries/CosmicQueriesPage"));
const DiscoveryEnginePage = lazy(() => import("@/modules/discovery-engine/DiscoveryEnginePage"));
const LaunchRiskPage = lazy(() => import("@/modules/launch-risk/LaunchRiskPage"));
const Globe3DPage = lazy(() => import("@/modules/globe-3d/Globe3DPage"));

const FormulasPage = lazy(() => import("@/modules/formulas/FormulasPage"));
const OverridesPage = lazy(() => import("@/core/settings/OverridesPage"));

const HomePage = lazy(() => import("@/core/home/HomePage"));
const AdminPage = lazy(() => import("@/core/admin/AdminPage"));
const SettingsPage = lazy(() => import("@/core/settings/SettingsPage"));
const PrivacyPage = lazy(() => import("@/core/legal/PrivacyPage"));
const TermsPage = lazy(() => import("@/core/legal/TermsPage"));
const NotFoundPage = lazy(() => import("@/core/not-found/NotFoundPage"));

function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const isInitializing = useAuthStore((s) => s.isInitializing);
  const checkSession = useAuthStore((s) => s.checkSession);

  useEffect(() => {
    if (isInitializing) {
      checkSession();
    }
  }, [isInitializing, checkSession]);

  if (isInitializing) {
    return null; // Waiting for session check
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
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
    <ErrorBoundary fullScreen>
    <Toaster position="bottom-right" theme="dark" richColors />
    <CookieBanner />
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/privacy" element={<Suspense fallback={null}><PrivacyPage /></Suspense>} />
      <Route path="/terms" element={<Suspense fallback={null}><TermsPage /></Suspense>} />
      <Route element={<ProtectedRoute />}>
        <Route element={<ShellWrapper />}>
          <Route path="/modules/cosmic-queries" element={<ErrorBoundary><Suspense fallback={null}><CosmicQueriesPage /></Suspense></ErrorBoundary>} />
          <Route path="/modules/discovery-engine" element={<ErrorBoundary><Suspense fallback={null}><DiscoveryEnginePage /></Suspense></ErrorBoundary>} />
          <Route
            path="/modules/launch-risk"
            element={
              <PremiumRoute moduleName="Launch Risk">
                <ErrorBoundary><Suspense fallback={null}><LaunchRiskPage /></Suspense></ErrorBoundary>
              </PremiumRoute>
            }
          />
          <Route
            path="/modules/globe-3d"
            element={
              <PremiumRoute moduleName="Globe 3D">
                <ErrorBoundary><Suspense fallback={null}><Globe3DPage /></Suspense></ErrorBoundary>
              </PremiumRoute>
            }
          />
          <Route path="/modules/formulas" element={<AdminRoute><ErrorBoundary><Suspense fallback={null}><FormulasPage /></Suspense></ErrorBoundary></AdminRoute>} />
          <Route path="/settings/overrides" element={<ErrorBoundary><Suspense fallback={null}><OverridesPage /></Suspense></ErrorBoundary>} />
          <Route
            path="/settings"
            element={
              <ErrorBoundary>
                <Suspense fallback={null}>
                  <SettingsPage />
                </Suspense>
              </ErrorBoundary>
            }
          />
          <Route
            path="/admin"
            element={
              <AdminRoute>
                <ErrorBoundary>
                  <Suspense fallback={null}>
                    <AdminPage />
                  </Suspense>
                </ErrorBoundary>
              </AdminRoute>
            }
          />
          <Route path="/" element={<ErrorBoundary><Suspense fallback={null}><HomePage /></Suspense></ErrorBoundary>} />
          <Route path="*" element={<ErrorBoundary><Suspense fallback={null}><NotFoundPage /></Suspense></ErrorBoundary>} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
    </ErrorBoundary>
  );
}
