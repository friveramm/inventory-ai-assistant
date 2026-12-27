import { type FormEvent, type ReactNode, useId, useState } from "react";
import { type Indicator, type Named, type Product, send, useApi } from "@/api";
import { Failure, Loading } from "@/components/feedback";
import { Gauge, GaugeKey } from "@/components/Gauge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { clp, coverage, units } from "@/format";

type Props = { item?: Indicator; isNew: boolean; onClose: () => void; onSaved: () => void };

export function ProductDialog({ item, isNew, onClose, onSaved }: Props) {
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        {isNew ? (
          <>
            <DialogTitle>Agregar producto</DialogTitle>
            <DialogDescription>
              Parte con stock cero. Después registra una entrada para sumar unidades.
            </DialogDescription>
            <ProductForm onSaved={onSaved} />
          </>
        ) : item ? (
          <>
            <DialogTitle>
              <span translate="no">{item.sku}</span>
            </DialogTitle>
            <DialogDescription>
              {item.name}. {item.category}
              {item.is_critical && ", repuesto crítico"}.
            </DialogDescription>
            <Gauge {...item} />
            <GaugeKey />
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
              <Fact label="Stock">{units(item.stock)} un.</Fact>
              <Fact label="Punto de reorden">{units(item.reorder_point)} un.</Fact>
              <Fact label="Nivel objetivo">{units(item.target_stock)} un.</Fact>
              <Fact label="Cobertura">{coverage(item.coverage_days)}</Fact>
              <Fact label="Plazo del proveedor">{item.lead_time_days} días</Fact>
              <Fact label="Costo unitario">{clp(item.unit_cost)}</Fact>
              <Fact label="Compra sugerida">
                {item.suggested_quantity ? `${units(item.suggested_quantity)} un.` : "Ninguna"}
              </Fact>
              <Fact label="Excedente">{clp(item.excess_value)}</Fact>
              <Fact label="Clase ABC y XYZ">
                {item.abc}
                {item.xyz}
              </Fact>
            </dl>
            <a
              className="w-fit font-medium text-primary underline underline-offset-4"
              href={`#/movimientos?producto=${item.sku}`}
            >
              Registrar movimiento
            </a>
            <EditProduct id={item.product_id} onSaved={onSaved} />
          </>
        ) : (
          <>
            <DialogTitle>Producto no encontrado</DialogTitle>
            <DialogDescription>Cierra esta ventana y búscalo en la lista.</DialogDescription>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="font-semibold">{children}</dd>
    </div>
  );
}

function EditProduct({ id, onSaved }: { id: number; onSaved: () => void }) {
  const { data, error, reload } = useApi<Product>(`/products/${id}`);
  return (
    <details className="disclosure">
      <summary>Editar datos</summary>
      {error ? (
        <Failure message={error} onRetry={reload} />
      ) : data ? (
        <ProductForm product={data} onSaved={onSaved} />
      ) : (
        <Loading />
      )}
    </details>
  );
}

function ProductForm({ product, onSaved }: { product?: Product; onSaved: () => void }) {
  const id = useId();
  const categories = useApi<Named[]>("/categories");
  const suppliers = useApi<Named[]>("/suppliers");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    const form = new FormData(event.currentTarget);
    setSaving(true);
    setError("");
    try {
      await send(product ? "PATCH" : "POST", product ? `/products/${product.id}` : "/products", {
        sku: form.get("sku"),
        name: form.get("name"),
        category_id: Number(form.get("category_id")),
        supplier_id: Number(form.get("supplier_id")),
        unit_cost: Number(form.get("unit_cost")),
        min_stock: Number(form.get("min_stock")),
        is_critical: form.has("is_critical"),
      });
      onSaved();
    } catch (failure) {
      setError((failure as Error).message);
      setSaving(false);
    }
  }

  const failed = categories.error ?? suppliers.error;
  if (failed)
    return (
      <Failure
        message={failed}
        onRetry={() => {
          categories.reload();
          suppliers.reload();
        }}
      />
    );
  if (!categories.data || !suppliers.data) return <Loading />;

  const common = (name: string) => ({
    id: id + name,
    name,
    className: "field",
    autoComplete: "off",
    required: true,
  });
  const options = (items: Named[]) =>
    items.map((item) => (
      <option key={item.id} value={item.id}>
        {item.name}
      </option>
    ));
  const field = (name: string, label: string, control: ReactNode) => (
    <div>
      <label htmlFor={id + name} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      {control}
    </div>
  );
  return (
    <form onSubmit={submit} className="mt-2 grid gap-4 sm:grid-cols-2">
      {field(
        "sku",
        "SKU",
        <input
          {...common("sku")}
          defaultValue={product?.sku}
          placeholder="FIL-0151…"
          pattern="[A-Za-z0-9\-]{3,30}"
          title="De 3 a 30 letras, números o guiones"
          spellCheck={false}
        />,
      )}
      {field("name", "Nombre", <input {...common("name")} defaultValue={product?.name} maxLength={120} />)}
      {field(
        "category_id",
        "Categoría",
        <select {...common("category_id")} defaultValue={product?.category_id}>
          {options(categories.data)}
        </select>,
      )}
      {field(
        "supplier_id",
        "Proveedor",
        <select {...common("supplier_id")} defaultValue={product?.supplier_id}>
          {options(suppliers.data)}
        </select>,
      )}
      {field(
        "unit_cost",
        "Costo unitario en pesos",
        <input {...common("unit_cost")} type="number" min={1} max={1e9} defaultValue={product?.unit_cost} />,
      )}
      {field(
        "min_stock",
        "Stock mínimo",
        <input {...common("min_stock")} type="number" min={0} defaultValue={product?.min_stock ?? 0} />,
      )}
      <label className="flex min-h-10 cursor-pointer items-center gap-2 sm:col-span-2">
        <input
          type="checkbox"
          name="is_critical"
          className="size-4"
          defaultChecked={product?.is_critical}
        />
        Es crítico para la continuidad operacional
      </label>
      {error && (
        <p role="alert" className="text-destructive sm:col-span-2">
          {error}
        </p>
      )}
      <Button type="submit" disabled={saving} className="sm:col-span-2">
        {saving ? "Guardando…" : product ? "Guardar cambios" : "Agregar producto"}
      </Button>
    </form>
  );
}
