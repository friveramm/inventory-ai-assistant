import type { Answer } from "@/api";

/* Las herramientas usan claves sin tildes. */
const ACCENTS: Record<string, string> = {
  accion: "acción",
  categoria: "categoría",
  critico: "crítico",
  criticos: "críticos",
  dias: "días",
  recomendacion: "recomendación",
  rotacion: "rotación",
};

function label(key: string) {
  const text = key
    .split("_")
    .map((word) => ACCENTS[word] ?? word)
    .join(" ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const shown = (value: unknown) => (typeof value === "number" ? value.toLocaleString("es-CL") : String(value));

export function Evidence({ items }: { items: Answer["evidence"] }) {
  return (
    <div className="panel mt-2 space-y-8 p-4">
      {items.map(({ tool, result }, index) => (
        <section key={index} aria-label={label(tool)}>
          <h3 className="mb-2 font-semibold">{label(tool)}</h3>
          <Facts entries={Object.entries(result).filter(([, value]) => typeof value !== "object")} />
          {Object.entries(result).map(([key, value]) =>
            Array.isArray(value) ? (
              <Rows key={key} rows={value} />
            ) : value && typeof value === "object" ? (
              <div key={key} className="mt-4">
                <h4 className="text-sm font-medium">{label(key)}</h4>
                <Facts entries={Object.entries(value)} />
              </div>
            ) : null,
          )}
        </section>
      ))}
    </div>
  );
}

function Facts({ entries }: { entries: [string, unknown][] }) {
  return (
    <dl className="text-sm">
      {entries.map(([key, value]) => (
        <div key={key} className="flex justify-between gap-6 border-b py-1.5">
          <dt className="text-muted-foreground">{label(key)}</dt>
          <dd className="text-right font-medium">{shown(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function Rows({ rows }: { rows: Record<string, unknown>[] }) {
  if (rows.length === 0) return null;
  return (
    <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Detalle de productos">
      <table className="data-table text-sm">
        <thead>
          <tr>
            {Object.keys(rows[0]).map((key) => (
              <th key={key}>{label(key)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {Object.entries(row).map(([key, value]) => (
                <td key={key} className={key === "producto" ? "min-w-48" : ""}>
                  {shown(value)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
