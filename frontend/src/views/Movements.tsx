import { type FormEvent, useId, useRef, useState } from "react";
import { type Indicator, type Indicators, type Movement, send, useApi } from "@/api";
import { Failure, Loading } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { formatMoment, units } from "@/format";
import { useRoute } from "@/route";

type Kind = Movement["kind"];
const KINDS: Record<Kind, { label: string; action: string; done: string }> = {
  in: { label: "Entrada", action: "Registrar entrada", done: "Entrada registrada" },
  out: { label: "Salida", action: "Registrar salida", done: "Salida registrada" },
  adjustment: { label: "Ajuste", action: "Registrar ajuste", done: "Ajuste registrado" },
};
const PAGE = 50;
const API_LIMIT = 200;

const signed = (kind: Kind, quantity: number) => (kind === "out" ? -quantity : quantity);

export function Movements() {
  const [limit, setLimit] = useState(PAGE);
  const products = useApi<Indicators>("/indicators/products");
  const movements = useApi<Movement[]>(`/movements?limit=${limit}`);
  const reload = () => {
    products.reload();
    movements.reload();
  };
  const error = products.error ?? movements.error;
  if (error) return <Failure message={error} onRetry={reload} />;
  if (!products.data || !movements.data) return <Loading />;

  const skus = new Map(products.data.items.map((item) => [item.product_id, item.sku]));
  return (
    <>
      <h1 className="mb-6 text-3xl">Movimientos</h1>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-8 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <MovementForm products={products.data.items} onSaved={reload} />
        <section aria-labelledby="historial">
          <h2 id="historial" className="mb-3 text-2xl">
            Últimos movimientos
          </h2>
          <div className="panel overflow-x-auto">
            {movements.data.length === 0 ? (
              <p className="p-6">Aún no hay movimientos. Registra la primera entrada.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Repuesto</th>
                    <th>Tipo</th>
                    <th className="text-right">Unidades</th>
                  </tr>
                </thead>
                <tbody>
                  {movements.data.map((movement) => {
                    const change = signed(movement.kind, movement.quantity);
                    return (
                      <tr key={movement.id}>
                        <td className="text-sm sm:whitespace-nowrap">{formatMoment(movement.moved_at)}</td>
                        <td>
                          <a
                            translate="no"
                            className="font-semibold whitespace-nowrap text-primary underline-offset-4 hover:underline"
                            href={`#/productos?ver=${movement.product_id}`}
                          >
                            {skus.get(movement.product_id)}
                          </a>
                        </td>
                        <td>{KINDS[movement.kind].label}</td>
                        <td className="text-right font-semibold whitespace-nowrap">
                          {change > 0 ? "+" : "−"}
                          {units(Math.abs(change))}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
          {movements.data.length === limit && limit < API_LIMIT && (
            <Button variant="outline" className="mt-4" onClick={() => setLimit(limit + PAGE)}>
              Mostrar más
            </Button>
          )}
        </section>
      </div>
    </>
  );
}

function MovementForm({ products, onSaved }: { products: Indicator[]; onSaved: () => void }) {
  const { params } = useRoute();
  const id = useId();
  const [sku, setSku] = useState(params.get("producto") ?? "");
  const [kind, setKind] = useState<Kind>("in");
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  /* Se reutiliza al reintentar para que el servidor no duplique el movimiento. */
  const pending = useRef({ content: "", id: "" });

  const product = products.find((item) => item.sku === sku.trim().toUpperCase());
  const quantity = /^-?\d+$/.test(text) ? Number(text) : 0;
  const valid = kind === "adjustment" ? quantity !== 0 : quantity > 0;
  const result = product && valid ? product.stock + signed(kind, quantity) : undefined;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    const reject = (field: string, problem: string) => {
      setMessage({ ok: false, text: problem });
      document.getElementById(id + field)?.focus();
    };
    if (!product) return reject("sku", "Elige un SKU de la lista.");
    if (result === undefined)
      return reject(
        "cantidad",
        kind === "adjustment"
          ? "Escribe un número entero distinto de cero."
          : "Escribe un número entero mayor que cero.",
      );
    if (result < 0)
      return reject("cantidad", `Solo hay ${units(product.stock)} unidades. Reduce la cantidad.`);

    const content = [product.product_id, kind, quantity].join();
    if (pending.current.content !== content) pending.current = { content, id: crypto.randomUUID() };
    setSaving(true);
    try {
      const saved = await send<{ resulting_stock: number }>("POST", "/movements", {
        product_id: product.product_id,
        kind,
        quantity,
        request_id: pending.current.id,
      });
      pending.current = { content: "", id: "" };
      setText("");
      setMessage({
        ok: true,
        text: `${KINDS[kind].done}. ${product.sku} queda con ${units(saved.resulting_stock)} unidades.`,
      });
      onSaved();
    } catch (failure) {
      setMessage({ ok: false, text: (failure as Error).message });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form noValidate onSubmit={submit} className="panel space-y-4 p-5" aria-label="Nuevo movimiento">
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Tipo</legend>
        <div className="grid grid-cols-3 rounded-md bg-muted p-1">
          {(Object.keys(KINDS) as Kind[]).map((key) => (
            <label
              key={key}
              className="relative cursor-pointer rounded-sm py-1.5 text-center font-medium has-checked:bg-card has-checked:shadow-sm has-focus-visible:outline-2 has-focus-visible:outline-ring"
            >
              <input
                type="radio"
                name="tipo"
                className="sr-only"
                checked={kind === key}
                onChange={() => setKind(key)}
              />
              {KINDS[key].label}
            </label>
          ))}
        </div>
      </fieldset>
      <div>
        <label htmlFor={`${id}sku`} className="mb-1 block text-sm font-medium">
          SKU del repuesto
        </label>
        <input
          id={`${id}sku`}
          name="sku"
          list={`${id}lista`}
          className="field"
          placeholder="SEL-0084…"
          autoComplete="off"
          spellCheck={false}
          value={sku}
          onChange={(event) => setSku(event.target.value)}
        />
        <datalist id={`${id}lista`}>
          {products.map((item) => (
            <option key={item.sku} value={item.sku}>
              {item.name}
            </option>
          ))}
        </datalist>
      </div>
      <div>
        <label htmlFor={`${id}cantidad`} className="mb-1 block text-sm font-medium">
          Unidades
        </label>
        <input
          id={`${id}cantidad`}
          name="cantidad"
          className="field"
          inputMode={kind === "adjustment" ? "text" : "numeric"}
          autoComplete="off"
          aria-describedby={`${id}ayuda`}
          value={text}
          onChange={(event) => setText(event.target.value.trim())}
        />
        <p id={`${id}ayuda`} className="mt-1 text-sm text-muted-foreground">
          {kind === "adjustment"
            ? "Usa un número negativo para descontar unidades."
            : "Se guarda con la fecha y hora actuales."}
        </p>
      </div>
      {product && (
        <p>
          Stock actual: <strong className="font-semibold">{units(product.stock)}</strong>
          {result !== undefined && (
            <>
              . Quedará en{" "}
              <strong className={`font-semibold ${result < 0 ? "text-destructive" : ""}`}>
                {units(result)}
              </strong>
            </>
          )}
          .
        </p>
      )}
      <p aria-live="polite" className={message.ok ? "text-primary" : "text-destructive"}>
        {message.text}
      </p>
      <Button type="submit" disabled={saving} className="w-full">
        {saving ? "Registrando…" : KINDS[kind].action}
      </Button>
    </form>
  );
}
