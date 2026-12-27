import { useCallback, useEffect, useState } from "react";

export type Indicator = {
  product_id: number;
  sku: string;
  name: string;
  category: string;
  is_critical: boolean;
  stock: number;
  value: number;
  inactive: boolean;
  coverage_days: number | null;
  abc: string;
  xyz: string;
  reorder_point: number;
  target_stock: number;
  suggested_quantity: number;
  excess_value: number;
  lead_time_days: number;
  unit_cost: number;
};
export type Indicators = { as_of: string; items: Indicator[] };
export type Summary = {
  as_of: string;
  inventory_value: number;
  excess_value: number;
  categories: { name: string; value: number; excess_value: number }[];
};
export type Plan = {
  items: { product: Indicator; quantity: number; cost: number }[];
  cost: number;
  full_cost: number;
  unfunded: number;
};
export type Named = { id: number; name: string };
export type Product = Named & {
  sku: string;
  category_id: number;
  supplier_id: number;
  unit_cost: number;
  min_stock: number;
  is_critical: boolean;
};
export type Movement = {
  id: number;
  product_id: number;
  kind: "in" | "out" | "adjustment";
  quantity: number;
  moved_at: string;
};
export type Answer = {
  text: string;
  source: "model" | "system";
  evidence: { tool: string; result: Record<string, unknown> }[];
};

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error("No hay conexión con la API. Revisa que esté iniciada y reintenta.");
  }
  const body = await response.json().catch(() => null);
  if (response.ok) return body as T;
  if (typeof body?.detail === "string") throw new Error(body.detail);
  throw new Error(
    response.status === 422
      ? "Hay datos que no son válidos. Revisa los campos."
      : "La API no respondió correctamente. Revisa que esté iniciada y reintenta.",
  );
}

export const send = <T>(method: "POST" | "PATCH", path: string, data: unknown) =>
  request<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

/* Conserva los datos anteriores mientras llega la respuesta nueva. */
export function useApi<T>(path: string) {
  const [state, setState] = useState<{ data?: T; error?: string }>({});
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const control = new AbortController();
    request<T>(path, { signal: control.signal })
      .then((data) => {
        if (!control.signal.aborted) setState({ data });
      })
      .catch((error: Error) => {
        if (!control.signal.aborted) setState({ error: error.message });
      });
    return () => control.abort();
  }, [path, version]);
  const reload = useCallback(() => setVersion((n) => n + 1), []);
  return { ...state, reload };
}
