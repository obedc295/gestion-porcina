import { Navigate, Outlet, useLocation } from "react-router-dom"

import { useAuth } from "../auth/AuthContext"
import { PageSpinner } from "./ui"

export function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()

  if (status === "loading") {
    return <PageSpinner label="Verificando sesión…" />
  }

  if (status === "unauthenticated") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  return <Outlet />
}
