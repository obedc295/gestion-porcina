import { X } from "lucide-react"
import { useEffect, useId, useRef, type ReactNode } from "react"

import { Button } from "./ui"
import { cn } from "../lib/utils"

interface ConfirmDialogProps {
  open: boolean
  title: string
  description?: ReactNode
  confirmLabel?: string
  cancelLabel?: string
  destructive?: boolean
  loading?: boolean
  disabled?: boolean
  onConfirm: () => void
  onCancel: () => void
  children?: ReactNode
}

/**
 * Diálogo de confirmación accesible para acciones importantes
 * (anulaciones, correcciones y otras operaciones con impacto).
 */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirmar",
  cancelLabel = "Cancelar",
  destructive = false,
  loading = false,
  disabled = false,
  onConfirm,
  onCancel,
  children,
}: ConfirmDialogProps) {
  const titleId = useId()
  const descriptionId = useId()
  const dialogRef = useRef<HTMLDivElement>(null)
  const confirmRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const previouslyFocused = document.activeElement as HTMLElement | null
    confirmRef.current?.focus()

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !loading) {
        event.preventDefault()
        onCancel()
        return
      }
      if (event.key !== "Tab") return
      const focusable = dialogRef.current?.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      )
      if (!focusable || focusable.length === 0) return
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener("keydown", onKeyDown)
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = "hidden"
    return () => {
      document.removeEventListener("keydown", onKeyDown)
      document.body.style.overflow = previousOverflow
      previouslyFocused?.focus()
    }
  }, [open, loading, onCancel])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center">
      <button
        type="button"
        className="absolute inset-0 bg-[#17211B]/45"
        aria-label="Cerrar diálogo"
        tabIndex={-1}
        onClick={() => {
          if (!loading) onCancel()
        }}
      />
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        className="relative m-0 max-h-[90vh] w-full overflow-y-auto rounded-t-2xl border border-[#E2E8E3] bg-white p-5 shadow-2xl sm:m-4 sm:max-w-lg sm:rounded-2xl"
      >
        <div className="flex items-start justify-between gap-3">
          <h2 id={titleId} className="text-lg font-semibold text-[#17211B]">
            {title}
          </h2>
          <button
            type="button"
            onClick={() => {
              if (!loading) onCancel()
            }}
            aria-label="Cerrar"
            className="rounded-lg p-1.5 text-[#66736A] transition hover:bg-[#F1F4F1] hover:text-[#17211B] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#174B3A]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {description ? (
          <div id={descriptionId} className="mt-2 text-sm text-[#526157]">
            {description}
          </div>
        ) : null}

        {children ? <div className="mt-4">{children}</div> : null}

        <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="secondary" onClick={onCancel} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button
            ref={confirmRef}
            variant={destructive ? "secondary" : "primary"}
            className={cn(
              destructive &&
                "border border-[#E8C4C4] bg-[#9B2C2C] text-white hover:bg-[#7A2020] focus-visible:outline-[#9B2C2C]",
            )}
            onClick={onConfirm}
            disabled={loading || disabled}
          >
            {loading ? "Procesando…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  )
}
