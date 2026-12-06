import { CheckCircle2, Info, X, XCircle } from "lucide-react"
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react"

import { cn } from "../lib/utils"

type ToastKind = "success" | "error" | "info"

interface ToastItem {
  id: number
  kind: ToastKind
  message: string
}

interface ToastApi {
  success: (message: string) => void
  error: (message: string) => void
  info: (message: string) => void
}

const ToastContext = createContext<ToastApi | null>(null)

const kindStyles: Record<ToastKind, string> = {
  success: "border-[#B9DCC7] bg-[#F0F8F3] text-[#1D633F]",
  error: "border-[#E8C4C4] bg-[#FFF7F7] text-[#7A2020]",
  info: "border-[#CFD8D1] bg-white text-[#34443A]",
}

const kindIcons: Record<ToastKind, typeof CheckCircle2> = {
  success: CheckCircle2,
  error: XCircle,
  info: Info,
}

const TOAST_DURATION_MS: Record<ToastKind, number> = {
  success: 4000,
  info: 5000,
  error: 9000,
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const nextId = useRef(1)
  const timers = useRef<number[]>([])

  const dismiss = useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id))
  }, [])

  const push = useCallback(
    (kind: ToastKind, message: string) => {
      const id = nextId.current++
      setItems((current) => [...current, { id, kind, message }])
      const timer = window.setTimeout(() => dismiss(id), TOAST_DURATION_MS[kind])
      timers.current.push(timer)
    },
    [dismiss],
  )

  useEffect(
    () => () => {
      for (const timer of timers.current) window.clearTimeout(timer)
    },
    [],
  )

  const api = useMemo<ToastApi>(
    () => ({
      success: (message: string) => push("success", message),
      error: (message: string) => push("error", message),
      info: (message: string) => push("info", message),
    }),
    [push],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-stretch gap-2 px-3 sm:inset-x-auto sm:right-6 sm:bottom-6 sm:left-auto sm:w-96 sm:px-0"
        role="status"
        aria-live="polite"
        aria-label="Mensajes del sistema"
      >
        {items.map((item) => {
          const Icon = kindIcons[item.kind]
          return (
            <div
              key={item.id}
              className={cn(
                "pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-lg",
                kindStyles[item.kind],
              )}
            >
              <Icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <p className="flex-1 font-medium">{item.message}</p>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                className="rounded p-1 opacity-70 transition hover:opacity-100 focus-visible:outline focus-visible:outline-2"
                aria-label="Cerrar mensaje"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastApi {
  const context = useContext(ToastContext)
  if (!context) {
    throw new Error("useToast debe usarse dentro de ToastProvider.")
  }
  return context
}
