import { QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"

import { AuthProvider } from "./auth/AuthContext"
import { AppShell } from "./components/AppShell"
import { ProtectedRoute } from "./components/ProtectedRoute"
import { ToastProvider } from "./components/Toast"
import { DashboardPage } from "./pages/DashboardPage"
import { AnimalDetailPage } from "./pages/AnimalDetailPage"
import { AnimalFormPage } from "./pages/AnimalFormPage"
import { AnimalsListPage } from "./pages/AnimalsListPage"
import { IngredientDetailPage } from "./pages/IngredientDetailPage"
import { IngredientFormPage } from "./pages/IngredientFormPage"
import { IngredientsListPage } from "./pages/IngredientsListPage"
import { LoginPage } from "./pages/LoginPage"
import { ProductionDetailPage } from "./pages/ProductionDetailPage"
import { ProductionFormPage } from "./pages/ProductionFormPage"
import { ProductionListPage } from "./pages/ProductionListPage"
import { PurchaseDetailPage } from "./pages/PurchaseDetailPage"
import { PurchaseFormPage } from "./pages/PurchaseFormPage"
import { PurchasesListPage } from "./pages/PurchasesListPage"
import { RecipeDetailPage } from "./pages/RecipeDetailPage"
import { RecipeFormPage } from "./pages/RecipeFormPage"
import { RecipesListPage } from "./pages/RecipesListPage"
import { FeedingHistoryPage } from "./pages/FeedingHistoryPage"
import { FeedingRecordFormPage } from "./pages/FeedingRecordFormPage"
import { FeedingStagesPage } from "./pages/FeedingStagesPage"
import { ExpensesListPage } from "./pages/ExpensesListPage"
import { ExpenseFormPage } from "./pages/ExpenseFormPage"
import { ExpenseDetailPage } from "./pages/ExpenseDetailPage"
import { CostsRedirect, ReportsPage } from "./pages/ReportsPage"
import { queryClient } from "./lib/query-client"

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/animales" element={<AnimalsListPage />} />
          <Route path="/animales/nuevo" element={<AnimalFormPage />} />
          <Route path="/animales/:id" element={<AnimalDetailPage />} />
          <Route path="/animales/:id/editar" element={<AnimalFormPage />} />
          <Route path="/ingredientes" element={<IngredientsListPage />} />
          <Route path="/ingredientes/nuevo" element={<IngredientFormPage />} />
          <Route path="/ingredientes/:id" element={<IngredientDetailPage />} />
          <Route path="/ingredientes/:id/editar" element={<IngredientFormPage />} />
          <Route path="/compras" element={<PurchasesListPage />} />
          <Route path="/compras/nueva" element={<PurchaseFormPage />} />
          <Route path="/compras/:id" element={<PurchaseDetailPage />} />
          <Route path="/formulas" element={<RecipesListPage />} />
          <Route path="/formulas/nueva" element={<RecipeFormPage />} />
          <Route path="/formulas/:id" element={<RecipeDetailPage />} />
          <Route path="/fabricacion" element={<ProductionListPage />} />
          <Route path="/fabricacion/nuevo" element={<ProductionFormPage />} />
          <Route path="/fabricacion/:id" element={<ProductionDetailPage />} />
          <Route path="/alimentacion/registro" element={<FeedingRecordFormPage />} />
          <Route path="/alimentacion/historial" element={<FeedingHistoryPage />} />
          <Route path="/programa-alimentacion" element={<FeedingStagesPage />} />
          <Route path="/gastos" element={<ExpensesListPage />} />
          <Route path="/gastos/nueva" element={<ExpenseFormPage />} />
          <Route path="/gastos/:id" element={<ExpenseDetailPage />} />
          <Route path="/gastos/:id/editar" element={<ExpenseFormPage />} />
          <Route path="/reportes" element={<ReportsPage />} />
          <Route path="/costos" element={<CostsRedirect />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  )
}

export default App
