import { useId, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { type Indicators, type Plan, type Summary, useApi } from "@/api";
import { Failure, Loading, ProductName } from "@/components/feedback";
import { Gauge, GaugeKey } from "@/components/Gauge";
import { clp, coverage, formatDay, millions, percent, units } from "@/format";

export default function Overview() {
  const summary = useApi<Summary>("/indicators/summary");
  const products = useApi<Indicators>("/indicators/products");
  const risks = useApi<Indicators>("/indicators/risks");
  const queries = [summary, products, risks];
  const error = queries.find((query) => query.error)?.error;
  if (error) return <Failure message={error} onRetry={() => queries.forEach((query) => query.reload())} />;
  if (!summary.data || !products.data || !risks.data) return <Loading />;

  const { inventory_value: total, excess_value: excess, as_of, categories } = summary.data;
  const critical = risks.data.items.filter((item) => item.is_critical);
  const surplus = products.data.items
    .filter((item) => item.excess_value > 0)
    .sort((a, b) => b.excess_value - a.excess_value)
    .slice(0, 5);
  return (
    <div className="space-y-12">
      <header>
        <h1 className="max-w-3xl text-3xl leading-tight md:text-4xl">
          {percent(excess, total)} del valor del inventario supera el nivel objetivo
        </h1>
        <p className="mt-3 max-w-[70ch] text-lg text-muted-foreground">
          Son {clp(excess)} de {clp(total)} al {formatDay(as_of)}. Es una estimación basada en la demanda
          pasada, no un ahorro garantizado.
        </p>
        {critical.length > 0 && (
          <p className="mt-4 max-w-[70ch] text-lg">
            {critical.length === 1
              ? "Un repuesto crítico podría agotarse"
              : `${critical.length} repuestos críticos podrían agotarse`}{" "}
            antes de que llegue un pedido hecho hoy:{" "}
            {critical.map((item, index) => (
              <span key={item.sku}>
                {index > 0 && ", "}
                <a
                  translate="no"
                  className="font-semibold whitespace-nowrap text-risk underline underline-offset-4"
                  href={`#/productos?ver=${item.product_id}`}
                >
                  {item.sku}
                </a>
              </span>
            ))}
            .
          </p>
        )}
      </header>
      <PurchasePlan />
      <section aria-labelledby="excedente">
        <h2 id="excedente" className="text-2xl">
          Qué dejar de comprar
        </h2>
        <p className="mt-1 mb-4 text-muted-foreground">
          Los productos con más dinero sobre su nivel objetivo.
        </p>
        {surplus.length === 0 ? (
          <p className="panel p-6">Ningún producto supera su nivel objetivo.</p>
        ) : (
          <ul className="panel divide-y">
            {surplus.map((item) => (
              <li
                key={item.sku}
                className="grid items-center gap-x-6 gap-y-2 px-4 py-3 sm:grid-cols-[1fr_1fr_8rem]"
              >
                <ProductName product={item}>
                  {item.name}.{" "}
                  {item.coverage_days === null
                    ? "Sin demanda reciente"
                    : `Alcanza para ${coverage(item.coverage_days)}`}
                </ProductName>
                <Gauge {...item} />
                <span className="font-semibold sm:text-right">{clp(item.excess_value)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <Categories categories={categories} />
    </div>
  );
}

function PurchasePlan() {
  const [budget, setBudget] = useState("2000000");
  const id = useId();
  const { data, error, reload } = useApi<Plan>(`/indicators/plan${budget && `?budget=${budget}`}`);
  return (
    <section aria-labelledby="plan">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="plan" className="text-2xl">
            Qué comprar primero
          </h2>
          <p className="mt-1 text-muted-foreground">
            Los críticos van primero; después, los que se agotan antes.
          </p>
        </div>
        <div className="w-full sm:w-56">
          <label htmlFor={id} className="mb-1 block text-sm font-medium">
            Presupuesto en pesos
          </label>
          <input
            id={id}
            name="presupuesto"
            className="field text-right"
            inputMode="numeric"
            autoComplete="off"
            placeholder="Sin límite"
            value={budget && units(Number(budget))}
            onChange={(event) => setBudget(event.target.value.replace(/\D/g, "").slice(0, 12))}
          />
        </div>
      </div>
      {error ? (
        <Failure message={error} onRetry={reload} />
      ) : !data ? (
        <Loading />
      ) : (
        <>
          <div className="panel overflow-x-auto">
            {data.items.length === 0 ? (
              <p className="p-6">
                {data.unfunded
                  ? "Ninguna compra sugerida cabe en este presupuesto. Aumenta el monto."
                  : "No hay compras sugeridas por ahora."}
              </p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Repuesto</th>
                    <th className="hidden w-56 lg:table-cell">Nivel de stock</th>
                    <th className="text-right">Comprar</th>
                    <th className="text-right">Costo</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map(({ product, quantity, cost }) => (
                    <tr key={product.sku}>
                      <td>
                        <ProductName product={product} />
                      </td>
                      <td className="hidden lg:table-cell">
                        <Gauge {...product} />
                      </td>
                      <td className="text-right whitespace-nowrap">{units(quantity)} un.</td>
                      <td className="text-right font-semibold">{clp(cost)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <p aria-live="polite" className="mt-3 text-muted-foreground">
            El plan cuesta {clp(data.cost)}. Comprar todo lo sugerido costaría {clp(data.full_cost)}.
            {data.unfunded > 0 && ` Productos que quedan sin financiar: ${data.unfunded}.`}
          </p>
        </>
      )}
      <div className="mt-3 hidden md:block">
        <GaugeKey />
      </div>
    </section>
  );
}

const SERIES = [
  { key: "needed", label: "Hasta el nivel objetivo", color: "var(--needed)" },
  { key: "excess_value", label: "Excedente", color: "var(--excess)" },
];

function Categories({ categories }: Pick<Summary, "categories">) {
  const rows = categories.map((c) => ({ ...c, needed: c.value - c.excess_value }));
  return (
    <section aria-labelledby="categorias">
      <h2 id="categorias" className="text-2xl">
        Dónde está el dinero
      </h2>
      <p className="mt-1 mb-4 text-muted-foreground">
        Valor del stock a costo por categoría, en millones de pesos.
      </p>
      <div className="panel p-4 md:p-6">
        <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {SERIES.map(({ key, label, color }) => (
            <li key={key} className="flex items-center gap-2">
              <span aria-hidden="true" className="size-3 rounded-xs" style={{ background: color }} />
              {label}
            </li>
          ))}
        </ul>
        <div aria-hidden="true">
          <ResponsiveContainer width="100%" height={rows.length * 40 + 32}>
            <BarChart
              data={rows}
              layout="vertical"
              margin={{ top: 0, right: 16, bottom: 0, left: 0 }}
              accessibilityLayer={false}
            >
              <XAxis
                type="number"
                tickFormatter={millions}
                axisLine={false}
                tickLine={false}
                tick={{ fill: "var(--muted-foreground)", fontSize: 13 }}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={112}
                axisLine={false}
                tickLine={false}
                tick={{ fill: "var(--foreground)", fontSize: 14 }}
              />
              <Tooltip
                cursor={{ fill: "var(--muted)" }}
                formatter={(value) => clp(Number(value))}
                itemStyle={{ color: "var(--foreground)" }}
                contentStyle={{ borderRadius: 8, borderColor: "var(--border)" }}
              />
              {SERIES.map(({ key, label, color }, index) => (
                <Bar
                  key={key}
                  dataKey={key}
                  name={label}
                  stackId="valor"
                  fill={color}
                  stroke="var(--card)"
                  barSize={20}
                  radius={index ? [0, 4, 4, 0] : 0}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <details className="disclosure mt-3">
          <summary>Ver como tabla</summary>
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Categoría</th>
                  <th className="text-right">Valor total</th>
                  <th className="text-right">Excedente</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.name}>
                    <td>{row.name}</td>
                    <td className="text-right">{clp(row.value)}</td>
                    <td className="text-right">{clp(row.excess_value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </div>
    </section>
  );
}
