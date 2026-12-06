import {
  BarChart3,
  Beaker,
  ClipboardList,
  Factory,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MoreHorizontal,
  Package,
  PiggyBank,
  Receipt,
  Search,
  ShoppingBasket,
  Wheat,
  X,
} from "lucide-react"
import { useState, type FormEvent } from "react"
import { NavLink, Outlet, useNavigate } from "react-router-dom"

import { useAuth } from "../auth/AuthContext"
import { Button } from "./ui"
import { cn } from "../lib/utils"

interface NavItem {
  to: string
  label: string
  icon: typeof PiggyBank
  end?: boolean
}

const navItems: NavItem[] = [
  { to: "/", label: "Panel", icon: LayoutDashboard, end: true },
  { to: "/animales", label: "Cerdos", icon: PiggyBank },
  { to: "/alimentacion/registro", label: "Alimentar", icon: Wheat },
  { to: "/ingredientes", label: "Ingredientes", icon: ShoppingBasket },
  { to: "/compras", label: "Compras", icon: Package },
  { to: "/formulas", label: "Fórmulas", icon: Beaker },
  { to: "/fabricacion", label: "Fabricar", icon: Factory },
  { to: "/gastos", label: "Gastos", icon: Receipt },
  { to: "/reportes", label: "Reportes", icon: BarChart3 },
]

/** Destinos principales de la barra inferior en móvil. */
const primaryMobileItems: NavItem[] = [
  navItems[1],
  navItems[2],
  navItems[3],
  navItems[7],
  navItems[8],
]

/** Resto de destinos disponibles desde «Más» en móvil. */
const secondaryMobileItems: NavItem[] = [
  navItems[0],
  navItems[4],
  navItems[5],
  navItems[6],
  { to: "/alimentacion/historial", label: "Historial de alimentación", icon: History },
  { to: "/programa-alimentacion", label: "Programa de alimentación", icon: Wheat },
]

function desktopNavClass({ isActive }: { isActive: boolean }) {
  return cn(
    "inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium transition",
    isActive
      ? "bg-[#E5F0E8] text-[#174B3A]"
      : "text-[#526157] hover:bg-[#F1F4F1] hover:text-[#17211B]",
  )
}

function bottomNavClass({ isActive }: { isActive: boolean }) {
  return cn(
    "flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-lg px-0.5 text-[10px] font-medium leading-tight transition",
    isActive ? "bg-[#E5F0E8] text-[#174B3A]" : "text-[#66736A]",
  )
}

function QuickSearch({ className }: { className?: string }) {
  const navigate = useNavigate()
  const [value, setValue] = useState("")

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const term = value.trim()
    navigate(term ? `/animales?q=${encodeURIComponent(term)}` : "/animales")
  }

  return (
    <form
      onSubmit={handleSubmit}
      role="search"
      className={cn("relative flex items-center", className)}
    >
      <Search
        className="pointer-events-none absolute left-3 h-4 w-4 text-[#66736A]"
        aria-hidden="true"
      />
      <input
        type="search"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder="Buscar cerdo…"
        aria-label="Buscar cerdos por identificador o nombre"
        className="min-h-10 w-full rounded-lg border border-[#CFD8D1] bg-white py-2 pl-9 pr-3 text-sm text-[#17211B] shadow-sm outline-none transition placeholder:text-[#8A968E] focus:border-[#2F855A] focus:ring-2 focus:ring-[#CDE3D5]"
      />
    </form>
  )
}

export function AppShell() {
  const { user, logout } = useAuth()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [mobileSearchOpen, setMobileSearchOpen] = useState(false)

  function closeMobileMenus() {
    setMobileMenuOpen(false)
    setMobileSearchOpen(false)
  }

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-[#17211B]">
      <header className="sticky top-0 z-30 border-b border-[#E2E8E3] bg-white/95 backdrop-blur">
        <div className="flex h-14 items-center gap-2 px-3 sm:gap-3 sm:px-6">
          <NavLink
            to="/"
            end
            className="flex min-w-0 shrink-0 items-center gap-2"
            onClick={closeMobileMenus}
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#174B3A] text-sm font-bold text-white">
              GP
            </span>
            <span className="hidden truncate text-base font-semibold sm:block">
              Gestión Porcina
            </span>
          </NavLink>

          <QuickSearch className="hidden flex-1 sm:flex sm:max-w-xs lg:max-w-sm" />

          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            <button
              type="button"
              onClick={() => {
                setMobileSearchOpen((open) => !open)
                setMobileMenuOpen(false)
              }}
              className="rounded-lg p-2.5 text-[#526157] transition hover:bg-[#F1F4F1] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#174B3A] sm:hidden"
              aria-label={mobileSearchOpen ? "Cerrar búsqueda" : "Buscar cerdos"}
              aria-expanded={mobileSearchOpen}
            >
              {mobileSearchOpen ? (
                <X className="h-5 w-5" aria-hidden="true" />
              ) : (
                <Search className="h-5 w-5" aria-hidden="true" />
              )}
            </button>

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
              <span className="hidden md:inline">Salir</span>
            </Button>
          </div>
        </div>

        {mobileSearchOpen ? (
          <div className="border-t border-[#E2E8E3] px-3 py-2 sm:hidden">
            <QuickSearch />
          </div>
        ) : null}
      </header>

      <div className="flex w-full">
        <aside
          className="sticky top-14 hidden h-[calc(100vh-3.5rem)] w-56 shrink-0 flex-col gap-1 overflow-y-auto border-r border-[#E2E8E3] bg-white px-3 py-4 lg:flex"
          aria-label="Navegación principal"
        >
          {navItems.map((item) => (
            <NavLink key={item.to} to={item.to} className={desktopNavClass} end={item.end}>
              <item.icon className="h-4 w-4" aria-hidden="true" />
              {item.label}
            </NavLink>
          ))}
          <div className="mt-3 border-t border-[#E2E8E3] pt-3">
            <p className="px-3 pb-1 text-xs font-semibold uppercase tracking-wide text-[#8A968E]">
              Alimentación
            </p>
            <NavLink to="/alimentacion/historial" className={desktopNavClass}>
              <History className="h-4 w-4" aria-hidden="true" />
              Historial
            </NavLink>
            <NavLink to="/programa-alimentacion" className={desktopNavClass}>
              <ClipboardList className="h-4 w-4" aria-hidden="true" />
              Programa y etapas
            </NavLink>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-4 py-5 pb-24 sm:px-6 sm:py-7 lg:px-8 lg:pb-10">
          <div className="mx-auto w-full max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>

      <nav
        className="fixed inset-x-0 bottom-0 z-30 border-t border-[#E2E8E3] bg-white px-1.5 pb-[env(safe-area-inset-bottom)] pt-1.5 lg:hidden"
        aria-label="Navegación móvil"
      >
        <div className="mx-auto grid max-w-lg grid-cols-6 gap-0.5">
          {primaryMobileItems.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={bottomNavClass}>
              <item.icon className="h-5 w-5" aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          ))}
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            className={cn(
              "flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-lg px-0.5 text-[10px] font-medium leading-tight text-[#66736A] transition",
              mobileMenuOpen && "bg-[#E5F0E8] text-[#174B3A]",
            )}
            aria-expanded={mobileMenuOpen}
            aria-haspopup="dialog"
          >
            <MoreHorizontal className="h-5 w-5" aria-hidden="true" />
            <span>Más</span>
          </button>
        </div>
      </nav>

      {mobileMenuOpen ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-[#17211B]/45"
            aria-label="Cerrar menú"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Más secciones"
            className="absolute inset-x-0 bottom-0 max-h-[85vh] overflow-y-auto rounded-t-2xl border-t border-[#E2E8E3] bg-white p-4 pb-[calc(1rem+env(safe-area-inset-bottom))] shadow-2xl"
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold">Más secciones</h2>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Cerrar"
                className="rounded-lg p-2 text-[#66736A] hover:bg-[#F1F4F1] focus-visible:outline focus-visible:outline-2"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <ul className="space-y-1">
              {secondaryMobileItems.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex min-h-12 items-center gap-3 rounded-lg px-3 text-sm font-medium transition",
                        isActive
                          ? "bg-[#E5F0E8] text-[#174B3A]"
                          : "text-[#34443A] hover:bg-[#F1F4F1]",
                      )
                    }
                  >
                    <item.icon className="h-5 w-5" aria-hidden="true" />
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  )
}
