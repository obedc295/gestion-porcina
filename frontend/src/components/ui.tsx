import { LoaderCircle, type LucideIcon } from "lucide-react"
import { Link } from "react-router-dom"
import {
  forwardRef,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type Ref,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react"

import { purposeLabel, statusLabel } from "../lib/animal-options"
import { cn } from "../lib/utils"
import type { AnimalStatus, ProductionPurpose } from "../types/animal"

type ButtonVariant = "primary" | "secondary" | "ghost"

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  ref?: Ref<HTMLButtonElement>
}

const buttonVariants: Record<ButtonVariant, string> = {
  primary: "bg-[#174B3A] text-white shadow-sm hover:bg-[#123D2F] focus-visible:outline-[#174B3A]",
  secondary:
    "border border-[#CFD8D1] bg-white text-[#17211B] hover:bg-[#F2F5F2] focus-visible:outline-[#174B3A]",
  ghost: "text-[#174B3A] hover:bg-[#EDF2EE] focus-visible:outline-[#174B3A]",
}

const buttonBase =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60"

export function Button({ className, variant = "primary", type = "button", ...props }: ButtonProps) {
  return (
    <button type={type} className={cn(buttonBase, buttonVariants[variant], className)} {...props} />
  )
}

interface ButtonLinkProps {
  to: string
  variant?: ButtonVariant
  className?: string
  children: ReactNode
}

export function ButtonLink({ to, variant = "primary", className, children }: ButtonLinkProps) {
  return (
    <Link to={to} className={cn(buttonBase, buttonVariants[variant], className)}>
      {children}
    </Link>
  )
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className, ...props }, ref) {
    return (
      <input
        ref={ref}
        className={cn(
          "min-h-11 w-full rounded-lg border border-[#CFD8D1] bg-white px-3 py-2 text-base text-[#17211B] shadow-sm outline-none transition placeholder:text-[#8A968E] focus:border-[#2F855A] focus:ring-2 focus:ring-[#CDE3D5]",
          className,
        )}
        {...props}
      />
    )
  },
)

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className, ...props }, ref) {
    return (
      <select
        ref={ref}
        className={cn(
          "min-h-11 w-full rounded-lg border border-[#CFD8D1] bg-white px-3 py-2 text-base text-[#17211B] shadow-sm outline-none transition focus:border-[#2F855A] focus:ring-2 focus:ring-[#CDE3D5]",
          className,
        )}
        {...props}
      />
    )
  },
)

export const Textarea = forwardRef<
  HTMLTextAreaElement,
  TextareaHTMLAttributes<HTMLTextAreaElement>
>(function Textarea({ className, ...props }, ref) {
  return (
    <textarea
      ref={ref}
      className={cn(
        "min-h-28 w-full rounded-lg border border-[#CFD8D1] bg-white px-3 py-2 text-base text-[#17211B] shadow-sm outline-none transition placeholder:text-[#8A968E] focus:border-[#2F855A] focus:ring-2 focus:ring-[#CDE3D5]",
        className,
      )}
      {...props}
    />
  )
})

interface FieldProps {
  label: string
  htmlFor: string
  error?: string
  hint?: string
  required?: boolean
  children: ReactNode
  className?: string
}

export function Field({ label, htmlFor, error, hint, required, children, className }: FieldProps) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-[#34443A]">
        {label}
        {required ? <span className="ml-1 text-[#9B2C2C]">*</span> : null}
      </label>
      {children}
      {hint && !error ? <p className="text-xs text-[#66736A]">{hint}</p> : null}
      {error ? (
        <p role="alert" className="text-sm font-medium text-[#9B2C2C]">
          {error}
        </p>
      ) : null}
    </div>
  )
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn("rounded-xl border border-[#E2E8E3] bg-white p-5 shadow-sm", className)}>
      {children}
    </div>
  )
}

interface PageHeaderProps {
  title: string
  subtitle?: string
  actions?: ReactNode
}

export function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  return (
    <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#17211B] sm:text-3xl">
          {title}
        </h1>
        {subtitle ? <p className="mt-1 max-w-2xl text-sm text-[#66736A]">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
    </header>
  )
}

export function PageSpinner({ label = "Cargando…" }: { label?: string }) {
  return (
    <div className="flex min-h-48 items-center justify-center gap-3 text-[#66736A]" role="status">
      <LoaderCircle className="h-5 w-5 animate-spin" aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

interface EmptyStateProps {
  icon: LucideIcon
  title: string
  description: string
  action?: ReactNode
}

export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <Card className="flex flex-col items-center py-10 text-center">
      <span className="rounded-full bg-[#EDF2EE] p-3 text-[#174B3A]">
        <Icon className="h-6 w-6" aria-hidden="true" />
      </span>
      <h2 className="mt-4 text-lg font-semibold text-[#17211B]">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-[#66736A]">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </Card>
  )
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-[#E8C4C4] bg-[#FFF7F7] p-4 text-sm text-[#7A2020]"
    >
      {message}
    </div>
  )
}

const statusClasses: Record<AnimalStatus, string> = {
  active: "bg-[#E5F3EA] text-[#1D633F] border-[#B9DCC7]",
  sold: "bg-[#EDF2FA] text-[#274C77] border-[#C6D5E8]",
  deceased: "bg-[#F5ECEC] text-[#7A2020] border-[#E3C8C8]",
  transferred: "bg-[#FFF4E0] text-[#7A5212] border-[#EAD4A8]",
  inactive: "bg-[#EEF0F0] text-[#4B565E] border-[#D3D9DD]",
}

export function StatusBadge({ status }: { status: AnimalStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold",
        statusClasses[status],
      )}
    >
      {statusLabel(status)}
    </span>
  )
}

export function PurposeBadge({ purpose }: { purpose: ProductionPurpose }) {
  return (
    <span className="inline-flex items-center rounded-full border border-[#D8E0DA] bg-[#F7F9F7] px-2.5 py-0.5 text-xs font-medium text-[#445147]">
      {purposeLabel(purpose)}
    </span>
  )
}
