import { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { ProtectedRoute, RoleRoute } from "./auth/ProtectedRoute";
import { AppShell } from "./components/AppShell";

const AuthPage = lazy(() => import("./pages/AuthPage").then((mod) => ({ default: mod.AuthPage })));
const ForgotPasswordPage = lazy(() => import("./pages/ForgotPasswordPage").then((mod) => ({ default: mod.ForgotPasswordPage })));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage").then((mod) => ({ default: mod.ResetPasswordPage })));
const EmployeeDashboard = lazy(() => import("./pages/EmployeeDashboard").then((mod) => ({ default: mod.EmployeeDashboard })));
const ManagerConsole = lazy(() => import("./pages/ManagerConsole").then((mod) => ({ default: mod.ManagerConsole })));
const ApprovalsQueue = lazy(() => import("./pages/ApprovalsQueue").then((mod) => ({ default: mod.ApprovalsQueue })));

function HomeRedirect() {
  const { user } = useAuth();
  if (!user) {
    return <Navigate replace to="/auth" />;
  }
  if (user.role === "manager" || user.role === "admin") {
    return <Navigate replace to="/manager" />;
  }
  return <Navigate replace to="/employee" />;
}

export default function App() {
  return (
    <Suspense fallback={<div className="center-state">Loading page...</div>}>
      <Routes>
        <Route element={<AuthPage />} path="/auth" />
        <Route element={<ForgotPasswordPage />} path="/forgot-password" />
        <Route element={<ResetPasswordPage />} path="/reset-password" />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppShell />}>
            <Route element={<EmployeeDashboard />} path="/employee" />
            <Route element={<RoleRoute allowedRoles={["manager", "admin"]} />}>
              <Route element={<ManagerConsole />} path="/manager" />
              <Route element={<ApprovalsQueue />} path="/approvals" />
            </Route>
          </Route>
        </Route>
        <Route element={<HomeRedirect />} path="*" />
      </Routes>
    </Suspense>
  );
}
