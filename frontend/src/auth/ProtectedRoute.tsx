import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "./AuthContext";
import { AuthUser } from "../lib/api";

export function ProtectedRoute() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return <div className="center-state">Loading account...</div>;
  }

  if (!user) {
    return <Navigate to="/auth" replace />;
  }

  return <Outlet />;
}

type RoleRouteProps = {
  allowedRoles: AuthUser["role"][];
};

export function RoleRoute({ allowedRoles }: RoleRouteProps) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return <div className="center-state">Loading account...</div>;
  }

  if (!user) {
    return <Navigate to="/auth" replace />;
  }

  if (!allowedRoles.includes(user.role)) {
    return <Navigate to="/employee" replace />;
  }

  return <Outlet />;
}
