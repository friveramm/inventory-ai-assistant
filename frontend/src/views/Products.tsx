import { ArrowDown, ArrowUp, Plus } from "lucide-react";
import { type Indicator, type Indicators, useApi } from "@/api";
import { Failure, Loading, ProductName } from "@/components/feedback";
import { Gauge, GaugeKey, levelStatus } from "@/components/Gauge";
import { Button } from "@/components/ui/button";
import { clp, coverage, units } from "@/format";
import { setParam, useRoute } from "@/route";
import { ProductDialog } from "./ProductDialog";

const LEVELS: Record<string, { label: string; test: (item: Indicator) => boolean }> = {
  reponer: { label: "Hay que reponer", test: (item) => levelStatus(item) === "risk" },
  excedente: { label: "Con excedente", test: (item) => levelStatus(item) === "excess" },
  criticos: { label: "Solo críticos", test: (item) => item.is_critical },
  detenidos: { label: "Sin salidas recientes", test: (item) => item.inactive },
};

const COLUMNS = [
  { key: "sku", label: "Repuesto", className: "", read: (item: Indicator) => item.sku },
  { key: "stock", label: "Stock", className: "text-right", read: (item: Indicator) => item.stock },
  {
    key: "cobertura",
    label: "Cobertura",
    className: "hidden text-right md:table-cell",
    read: (item: Indicator) => item.coverage_days,
  },
  {
    key: "valor",
    label: "Valor",
    className: "hidden text-right sm:table-cell",
    read: (item: Indicator) => item.value,
  },
  {
    key: "clase",
    label: "Clase",
    className: "hidden lg:table-cell",
    read: (item: Indicator) => item.abc + item.xyz,
  },
];

const plain = (text: string) =>
  text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().trim();

/* Los productos sin demanda quedan al final: no hay cobertura que comparar. */
function sorted(items: Indicator[], order: string) {
  const { read } = COLUMNS.find(({ key }) => key === order.replace("-", "")) ?? COLUMNS[0];
  const direction = order.startsWith("-") ? -1 : 1;
  return items.sort((a, b) => {
    const [x, y] = [read(a), read(b)];
    if (x === null || y === null) return Number(x === null) - Number(y === null);
    return x === y ? 0 : x < y ? -direction : direction;
  });
}

export function Products() {
  const { params } = useRoute();
  const { data, error, reload } = useApi<Indicators>("/indicators/products");
  if (error) return <Failure message={error} onRetry={reload} />;
  if (!data) return <Loading />;

  const set = (key: string, value: string) => setParam("productos", params, key, value);
  const search = params.get("buscar") ?? "";
  const category = params.get("categoria") ?? "";
  const level = params.get("nivel") ?? "";
  const order = params.get("orden") ?? "sku";
  const opened = params.get("ver");
  const categories = [...new Set(data.items.map((item) => item.category))].sort();
  const rows = sorted(
    data.items.filter(
      (item) =>
        plain(`${item.sku} ${item.name}`).includes(plain(search)) &&
        (!category || item.category === category) &&
        (LEVELS[level]?.test(item) ?? true),
    ),
    order,
  );
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl">Productos</h1>
        <Button onClick={() => set("ver", "nuevo")}>
          <Plus aria-hidden="true" />
          Agregar producto
        </Button>
      </div>
      <search className="mb-4 grid gap-3 sm:grid-cols-3">
        <input
          type="search"
          name="buscar"
          aria-label="Buscar por SKU o nombre"
          placeholder="Buscar SKU o nombre…"
          autoComplete="off"
          spellCheck={false}
          className="field"
          value={search}
          onChange={(event) => set("buscar", event.target.value)}
        />
        <select
          name="categoria"
          aria-label="Categoría"
          className="field"
          value={category}
          onChange={(event) => set("categoria", event.target.value)}
        >
          <option value="">Todas las categorías</option>
          {categories.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <select
          name="nivel"
          aria-label="Estado"
          className="field"
          value={level}
          onChange={(event) => set("nivel", event.target.value)}
        >
          <option value="">Todos los estados</option>
          {Object.entries(LEVELS).map(([key, { label }]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </search>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p aria-live="polite" className="text-muted-foreground">
          {rows.length} de {data.items.length} productos
        </p>
        <div className="hidden sm:block">
          <GaugeKey />
        </div>
      </div>
      <div className="panel overflow-x-auto">
        {rows.length === 0 ? (
          <p className="p-6">Ningún producto coincide. Prueba con otra búsqueda o quita un filtro.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {COLUMNS.map(({ key, label, className }) => {
                  const up = order === key;
                  const down = order === `-${key}`;
                  return (
                    <th
                      key={key}
                      className={className}
                      aria-sort={up ? "ascending" : down ? "descending" : undefined}
                    >
                      <button
                        type="button"
                        className="inline-flex cursor-pointer items-center gap-1 rounded-sm py-1 hover:text-foreground"
                        onClick={() => set("orden", up ? `-${key}` : key)}
                      >
                        {label}
                        {up && <ArrowUp aria-hidden="true" className="size-3.5" />}
                        {down && <ArrowDown aria-hidden="true" className="size-3.5" />}
                      </button>
                    </th>
                  );
                })}
                <th className="hidden w-48 sm:table-cell">Nivel de stock</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.sku}>
                  <td>
                    <ProductName product={item} />
                  </td>
                  <td className="text-right">{units(item.stock)}</td>
                  <td className="hidden text-right whitespace-nowrap md:table-cell">
                    {coverage(item.coverage_days)}
                  </td>
                  <td className="hidden text-right sm:table-cell">{clp(item.value)}</td>
                  <td className="hidden lg:table-cell">
                    {item.abc}
                    {item.xyz}
                  </td>
                  <td className="hidden sm:table-cell">
                    <Gauge {...item} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {opened && (
        <ProductDialog
          key={opened}
          item={data.items.find((item) => String(item.product_id) === opened)}
          isNew={opened === "nuevo"}
          onClose={() => set("ver", "")}
          onSaved={() => {
            reload();
            set("ver", "");
          }}
        />
      )}
    </>
  );
}
