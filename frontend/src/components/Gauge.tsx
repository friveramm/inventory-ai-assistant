import type { Indicator } from "@/api";
import { units } from "@/format";

type Levels = Pick<Indicator, "stock" | "reorder_point" | "target_stock">;

export function levelStatus({ stock, reorder_point, target_stock }: Levels) {
  if (stock > target_stock) return "excess";
  /* Sin demanda, el objetivo es cero y no hay nada que reponer. */
  return target_stock > 0 && stock <= reorder_point ? "risk" : "needed";
}

/* La escala va de cero al doble del objetivo: la marca del objetivo queda
   siempre al centro y los productos se comparan de un vistazo. */
export function Gauge(levels: Levels) {
  const { stock, reorder_point, target_stock } = levels;
  const at = (value: number) => Math.min(100, (value / (target_stock * 2 || 1)) * 100);
  const status = levelStatus(levels);
  const text = `Stock ${units(stock)}, reponer desde ${units(reorder_point)}, objetivo ${units(target_stock)}`;
  return (
    <div role="img" aria-label={text} title={text} className="relative h-5 w-full min-w-28">
      <div className="absolute inset-x-0 top-1.5 flex h-2 overflow-hidden rounded-r-sm bg-muted">
        <div
          className={status === "risk" ? "bg-risk" : "bg-needed"}
          style={{ width: `${at(Math.min(stock, target_stock))}%` }}
        />
        {status === "excess" && (
          <div className="bg-excess" style={{ width: `${at(stock) - at(target_stock)}%` }} />
        )}
      </div>
      {target_stock > 0 && (
        <>
          <div
            className="absolute top-0.5 h-4 w-0.5 -translate-x-px bg-card"
            style={{ left: `${at(reorder_point)}%` }}
          />
          <div
            className="absolute top-0.5 h-4 w-px bg-foreground/60"
            style={{ left: `${at(reorder_point)}%` }}
          />
          <div className="absolute top-0 left-1/2 h-5 w-0.5 -translate-x-px bg-foreground" />
        </>
      )}
    </div>
  );
}

export function GaugeKey() {
  const item = (mark: string, label: string) => (
    <li className="flex items-center gap-2">
      <span aria-hidden="true" className={mark} />
      {label}
    </li>
  );
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground">
      {item("h-2 w-4 rounded-r-sm bg-risk", "Hay que reponer")}
      {item("h-2 w-4 rounded-r-sm bg-needed", "Nivel necesario")}
      {item("h-2 w-4 rounded-r-sm bg-excess", "Excedente")}
      {item("h-4 w-px bg-foreground/60", "Punto de reorden")}
      {item("h-4 w-0.5 bg-foreground", "Nivel objetivo")}
    </ul>
  );
}
