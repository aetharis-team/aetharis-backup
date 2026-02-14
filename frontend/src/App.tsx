import { useEffect } from "react";
import { Routes, Route, Navigate, Outlet } from "react-router-dom";
import { useAuthStore } from "@/store/auth";
import Login from "@/core/auth/Login";
import Register from "@/core/auth/Register";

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

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/*" element={<div>Aetharis Shell (placeholder)</div>} />
      </Route>
    </Routes>
  );
}
