import { ArrowLeftRight, LayoutDashboard, MessageSquareText, Package } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { Loading } from "./components/feedback";
import { useRoute } from "./route";
import { Assistant, type Exchange } from "./views/Assistant";
import { Movements } from "./views/Movements";
import { Products } from "./views/Products";

/* Solo esta vista usa la librería de gráficos. */
const Overview = lazy(() => import("./views/Overview"));

const VIEWS = [
  { path: "", label: "Decisiones", icon: LayoutDashboard },
  { path: "productos", label: "Productos", icon: Package },
  { path: "movimientos", label: "Movimientos", icon: ArrowLeftRight },
  { path: "asistente", label: "Asistente", icon: MessageSquareText },
];

export function App() {
  const { path } = useRoute();
  /* La conversación sobrevive al cambio de vista. */
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[13rem_minmax(0,1fr)]">
      <a
        href="#contenido"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("contenido")?.focus();
        }}
        className="sr-only z-50 rounded-md bg-card px-4 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:px-4 focus:py-2"
      >
        Saltar al contenido
      </a>
      <header className="sticky top-0 z-10 bg-rail text-rail-foreground md:flex md:h-dvh md:flex-col">
        <p className="px-5 pt-3 font-heading text-lg leading-tight font-semibold text-white md:pt-6 md:text-xl">
          Inventario de repuestos
        </p>
        <nav aria-label="Principal" className="flex px-2 py-2 md:mt-6 md:flex-col md:gap-1 md:px-3">
          {VIEWS.map(({ path: target, label, icon: Icon }) => (
            <a
              key={target}
              href={`#/${target}`}
              aria-current={path === target ? "page" : undefined}
              className="flex min-w-0 flex-1 flex-col items-center gap-1 rounded-md px-1 py-2 text-sm font-medium transition-colors duration-150 hover:bg-white/10 focus-visible:-outline-offset-2 focus-visible:outline-white aria-[current]:bg-white/15 aria-[current]:text-white md:flex-none md:flex-row md:gap-3 md:px-3 md:text-base"
            >
              <Icon aria-hidden="true" className="size-5 shrink-0" />
              {label}
            </a>
          ))}
        </nav>
        <p className="mt-auto hidden px-5 pb-6 text-sm md:block">Datos sintéticos de demostración</p>
      </header>
      <main
        id="contenido"
        tabIndex={-1}
        className="mx-auto w-full max-w-6xl px-4 py-6 outline-none md:px-8 md:py-10"
      >
        {path === "productos" ? (
          <Products />
        ) : path === "movimientos" ? (
          <Movements />
        ) : path === "asistente" ? (
          <Assistant exchanges={exchanges} onChange={setExchanges} />
        ) : (
          <Suspense fallback={<Loading />}>
            <Overview />
          </Suspense>
        )}
        <p className="mt-10 text-sm text-muted-foreground md:hidden">Datos sintéticos de demostración</p>
      </main>
    </div>
  );
}
