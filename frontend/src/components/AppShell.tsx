import {
  BarChart3,
  Beaker,
  Factory,
  Home,
  LogOut,
  Package,
  Receipt,
  ShoppingBasket,
  Wheat,
} from "lucide-react"
import { NavLink, Outlet } from "react-router-dom"

import { useAuth } from "../auth/AuthContext"
import { Button } from "./ui"
import { cn } from "../lib/utils"

const navItems = [
  { to: "/animales", label: "Cerdos", icon: Home },
  { to: "/alimentacion/registro", label: "Alimentar", icon: Wheat },
  { to: "/ingredientes", label: "Ingredientes", icon: ShoppingBasket },
  { to: "/compras", label: "Compras", icon: Package },
  { to: "/formulas", label: "Fórmulas", icon: Beaker },
  { to: "/fabricacion", label: "Fabricar", icon: Factory },
  { to: "/gastos", label: "Gastos", icon: Receipt },
  { to: "/reportes", label: "Reportes", icon: BarChart3 },
]

function navClass({ isActive }: { isActive: boolean }) {
  return cn(
    "inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium transition",
    isActive
      ? "bg-[#E5F0E8] text-[#174B3A]"
      : "text-[#526157] hover:bg-[#F1F4F1] hover:text-[#17211B]",
  )
}

export function AppShell() {
  const { user, logout } = useAuth()

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-[#17211B]">
      <header className="sticky top-0 z-20 border-b border-[#E2E8E3] bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <NavLink to="/animales" className="flex min-w-0 items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#174B3A] text-sm font-bold text-white">
              GP
            </span>
            <span className="truncate text-base font-semibold">Gestión Porcina</span>
          </NavLink>

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Navegación principal">
            {navItems.map((item) => (
              <NavLink key={item.to} to={item.to} className={navClass} end>
                <item.icon className="h-4 w-4" aria-hidden="true" />
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <span className="hidden max-w-32 truncate text-sm text-[#66736A] sm:block">
              {user?.username}
            </span>
            <Button
              variant="ghost"
              className="min-h-10 px-2"
              onClick={() => void logout()}
              aria-label="Cerrar sesión"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Salir</span>
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 py-6 pb-24 sm:px-6 sm:py-8 sm:pb-10">
        <Outlet />
      </main>

      <nav
        className="fixed inset-x-0 bottom-0 z-20 border-t border-[#E2E8E3] bg-white px-2 py-1.5 lg:hidden"
        aria-label="Navegación móvil"
      >
        <div className="mx-auto grid max-w-3xl grid-cols-4 gap-1 sm:grid-cols-8">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              className={({ isActive }) =>
                cn(
                  "flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-[11px] font-medium",
                  isActive ? "bg-[#E5F0E8] text-[#174B3A]" : "text-[#66736A]",
                )
              }
            >
              <item.icon className="h-4 w-4" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  )
}
