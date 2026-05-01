import { Link, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export function AppShell() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const isManagerOrAdmin = user?.role === "manager" || user?.role === "admin";

  function navClass(path: string) {
    return location.pathname === path ? "active" : "";
  }

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <aside aria-label="Primary sidebar" className="sidebar">
        <h1>Workforce</h1>
        <p className="sidebar-user">{user?.username} • {user?.role}</p>
        <nav aria-label="Main navigation">
          <Link className={navClass("/employee")} to="/employee">
            Employee Hub
          </Link>
          {isManagerOrAdmin && (
            <Link className={navClass("/manager")} to="/manager">
              Manager Console
            </Link>
          )}
          {isManagerOrAdmin && (
            <Link className={navClass("/approvals")} to="/approvals">
              Approval Queue
            </Link>
          )}
        </nav>
        <button onClick={logout} type="button">
          Sign out
        </button>
      </aside>
      <main className="content" id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
