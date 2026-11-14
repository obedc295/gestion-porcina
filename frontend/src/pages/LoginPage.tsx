import { useState, type FormEvent } from "react"
import { Navigate, useLocation, useNavigate } from "react-router-dom"

import { useAuth } from "../auth/AuthContext"
import { Button, Field, Input, PageSpinner } from "../components/ui"
import { apiErrorMessage } from "../lib/api"

export function LoginPage() {
  const { status, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? "/animales"
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [submitting, setSubmitting] = useState(false)

  if (status === "loading") {
    return <PageSpinner label="Verificando sesión…" />
  }

  if (status === "authenticated") {
    return <Navigate to={from} replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setSubmitting(true)
    try {
      await login(username.trim(), password)
      navigate(from, { replace: true })
    } catch (loginError) {
      setError(apiErrorMessage(loginError))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#F7F8F6] px-4 py-10 text-[#17211B]">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-[#174B3A] text-lg font-bold text-white">
            GP
          </span>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Gestión Porcina</h1>
          <p className="mt-2 text-sm text-[#66736A]">
            Ingresa para administrar la ficha de cada cerdo.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-[#E2E8E3] bg-white p-6 shadow-sm"
        >
          <Field label="Usuario" htmlFor="username" required>
            <Input
              id="username"
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              required
            />
          </Field>

          <Field label="Contraseña" htmlFor="password" required>
            <Input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </Field>

          {error ? (
            <p role="alert" className="rounded-lg bg-[#FFF4F4] p-3 text-sm text-[#7A2020]">
              {error}
            </p>
          ) : null}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Ingresando…" : "Iniciar sesión"}
          </Button>
        </form>

        <p className="mt-4 text-center text-xs text-[#66736A]">
          Acceso administrativo. La sesión se mantiene con cookies seguras.
        </p>
      </div>
    </main>
  )
}
