import { QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"

import { AuthProvider } from "./auth/AuthContext"
import { AppShell } from "./components/AppShell"
import { ProtectedRoute } from "./components/ProtectedRoute"
import { AnimalDetailPage } from "./pages/AnimalDetailPage"
import { AnimalFormPage } from "./pages/AnimalFormPage"
import { AnimalsListPage } from "./pages/AnimalsListPage"
import { LoginPage } from "./pages/LoginPage"
import { queryClient } from "./lib/query-client"

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/animales" element={<AnimalsListPage />} />
          <Route path="/animales/nuevo" element={<AnimalFormPage />} />
          <Route path="/animales/:id" element={<AnimalDetailPage />} />
          <Route path="/animales/:id/editar" element={<AnimalFormPage />} />
        </Route>
      </Route>
      <Route path="/" element={<Navigate to="/animales" replace />} />
      <Route path="*" element={<Navigate to="/animales" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

export default App
