const apiUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1"

function App() {
  return (
    <main className="min-h-screen bg-[#F7F8F6] text-[#17211B]">
      <div className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center px-6 py-12">
        <span className="mb-4 w-fit rounded-full bg-[#E2E8E3] px-3 py-1 text-sm font-medium text-[#174B3A]">
          Fase 1 · Infraestructura
        </span>
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">Gestión Porcina</h1>
        <p className="mt-4 max-w-2xl text-lg text-[#66736A]">
          Sistema para administrar animales, alimentación, inventario y costos de la granja.
        </p>

        <section className="mt-8 rounded-xl border border-[#E2E8E3] bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Servicios configurados</h2>
          <ul className="mt-4 space-y-3 text-[#17211B]">
            <li className="flex items-start gap-3">
              <span
                className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[#2F855A]"
                aria-hidden="true"
              />
              <span>
                Backend FastAPI con endpoints de salud{" "}
                <code className="rounded bg-[#F7F8F6] px-1.5 py-0.5 text-sm">/health/live</code> y{" "}
                <code className="rounded bg-[#F7F8F6] px-1.5 py-0.5 text-sm">/health/ready</code>.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <span
                className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[#2F855A]"
                aria-hidden="true"
              />
              <span>Base de datos PostgreSQL con volumen persistente y healthcheck.</span>
            </li>
            <li className="flex items-start gap-3">
              <span
                className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[#2F855A]"
                aria-hidden="true"
              />
              <span>Frontend React + TypeScript + Vite, adaptable a móvil y escritorio.</span>
            </li>
          </ul>
        </section>

        <p className="mt-6 text-sm text-[#66736A]">
          API configurada en <code className="break-all">{apiUrl}</code>
        </p>
        <p className="mt-2 text-sm text-[#66736A]">
          Aún no se han implementado funcionalidades de negocio.
        </p>
      </div>
    </main>
  )
}

export default App
