import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Indicator } from "./api";
import { App } from "./App";

const product = (values: Partial<Indicator>): Indicator => ({
  product_id: 1,
  sku: "SEL-0001",
  name: "Sello modelo 0001",
  category: "Sellos",
  is_critical: false,
  stock: 10,
  value: 10000,
  inactive: false,
  coverage_days: 30,
  abc: "A",
  xyz: "X",
  reorder_point: 5,
  target_stock: 20,
  suggested_quantity: 0,
  excess_value: 0,
  lead_time_days: 7,
  unit_cost: 1000,
  ...values,
});
const items = [
  product({}),
  product({ product_id: 2, sku: "FUS-0002", name: "Fusión térmica", stock: 2, is_critical: true, coverage_days: null }),
  product({ product_id: 3, sku: "ROD-0003", name: "Rodamiento", stock: 90, coverage_days: 300, excess_value: 70000 }),
];

type Reply = { status?: number; body: unknown };
let replies: Record<string, (init?: RequestInit) => Reply | Promise<Reply>>;
const calls: { path: string; body: Record<string, unknown> }[] = [];

beforeEach(() => {
  calls.length = 0;
  replies = {
    "/indicators/products": () => ({ body: { as_of: "2026-11-30", items } }),
    "/movements": () => ({
      body: [{ id: 1, product_id: 1, kind: "out", quantity: 1200, moved_at: "2026-11-30T17:19:00" }],
    }),
  };
  Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const path = url.replace("/api", "").split("?")[0];
    const method = init?.method ?? "GET";
    if (method !== "GET") calls.push({ path, body: JSON.parse(String(init?.body)) });
    const reply = replies[method === "GET" ? path : `${method} ${path}`];
    if (!reply) throw new TypeError("sin conexión");
    const { status = 200, body } = await reply(init);
    return new Response(JSON.stringify(body), { status });
  });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(hash: string) {
  window.location.hash = hash;
  render(<App />);
  return userEvent.setup();
}
const skus = () =>
  within(screen.getByRole("table")).getAllByRole("link").map((link) => link.textContent);

test("busca sin tildes, guarda el filtro en la URL y ordena sin demanda al final", async () => {
  const user = open("#/productos");
  await user.type(await screen.findByRole("searchbox"), "fusion");
  expect(skus()).toEqual(["FUS-0002"]);
  expect(window.location.hash).toContain("buscar=fusion");

  await user.clear(screen.getByRole("searchbox"));
  await user.click(screen.getByRole("button", { name: "Cobertura" }));
  expect(skus()).toEqual(["SEL-0001", "ROD-0003", "FUS-0002"]);
  await user.click(screen.getByRole("button", { name: "Cobertura" }));
  expect(skus()).toEqual(["ROD-0003", "SEL-0001", "FUS-0002"]);
});

test("filtra por estado del stock", async () => {
  const user = open("#/productos");
  await user.selectOptions(await screen.findByLabelText("Estado"), "Hay que reponer");
  expect(skus()).toEqual(["FUS-0002"]);
  await user.selectOptions(screen.getByLabelText("Estado"), "Con excedente");
  expect(skus()).toEqual(["ROD-0003"]);
});

test("impide una salida mayor que el stock sin llamar a la API", async () => {
  const user = open("#/movimientos?producto=SEL-0001");
  await user.click(await screen.findByRole("radio", { name: "Salida" }));
  await user.type(screen.getByLabelText("Unidades"), "11");
  await user.click(screen.getByRole("button", { name: "Registrar salida" }));
  expect(screen.getByText("Solo hay 10 unidades. Reduce la cantidad.")).toBeTruthy();
  expect(calls).toHaveLength(0);
});

test("reintenta un movimiento fallido con el mismo identificador", async () => {
  replies["POST /movements"] = () => ({ status: 503, body: { detail: "La base no está disponible." } });
  const user = open("#/movimientos?producto=sel-0001");
  await user.type(await screen.findByLabelText("Unidades"), "5");
  await user.click(screen.getByRole("button", { name: "Registrar entrada" }));
  await screen.findByText("La base no está disponible.");

  replies["POST /movements"] = () => ({ status: 201, body: { resulting_stock: 15 } });
  await user.click(screen.getByRole("button", { name: "Registrar entrada" }));
  await screen.findByText("Entrada registrada. SEL-0001 queda con 15 unidades.");
  expect(calls).toHaveLength(2);
  expect(calls[1].body).toEqual(calls[0].body);
  expect(calls[0].body).toMatchObject({ product_id: 1, kind: "in", quantity: 5 });

  await user.type(screen.getByLabelText("Unidades"), "5");
  await user.click(screen.getByRole("button", { name: "Registrar entrada" }));
  await waitFor(() => expect(calls).toHaveLength(3));
  expect(calls[2].body.request_id).not.toBe(calls[0].body.request_id);
});

test("muestra las salidas en negativo y con separador de miles", async () => {
  open("#/movimientos");
  expect(await screen.findByText("−1.200")).toBeTruthy();
});

test("el asistente muestra los datos usados y envía el historial", async () => {
  replies["POST /assistant"] = () => ({
    body: {
      text: "Compra **SEL-0001**.",
      source: "model",
      evidence: [{ tool: "plan_de_compra", arguments: {}, result: { costo_del_plan: "$5.000" } }],
    },
  });
  const user = open("#/asistente");
  await user.click(await screen.findByRole("button", { name: "¿Dónde puedo ahorrar?" }));
  expect((await screen.findByText("SEL-0001")).tagName).toBe("STRONG");
  expect(screen.getByText("$5.000")).toBeTruthy();

  await user.type(screen.getByLabelText("Pregunta"), "¿Y después?{Enter}");
  await waitFor(() => expect(calls).toHaveLength(2));
  expect(calls[1].body.history).toEqual([
    { role: "user", text: "¿Dónde puedo ahorrar?" },
    { role: "assistant", text: "Compra **SEL-0001**." },
  ]);
});

test("sin el modelo muestra el aviso y los datos una sola vez", async () => {
  replies["POST /assistant"] = () => ({
    body: {
      text: "El modelo no pudo responder.\n- costo: $5.000",
      source: "system",
      evidence: [{ tool: "plan_de_compra", arguments: {}, result: { costo: "$5.000" } }],
    },
  });
  const user = open("#/asistente");
  await user.click(await screen.findByRole("button", { name: "¿Dónde puedo ahorrar?" }));
  expect(await screen.findByText("El modelo no pudo responder.")).toBeTruthy();
  expect(screen.getAllByText(/\$5\.000/)).toHaveLength(1);
  expect(screen.getByRole("group").hasAttribute("open")).toBe(true);
});

test("explica la falta de conexión y permite reintentar", async () => {
  const working = replies["/indicators/products"];
  delete replies["/indicators/products"];
  const user = open("#/productos");
  expect(await screen.findByText(/No hay conexión con la API/)).toBeTruthy();
  replies["/indicators/products"] = working;
  await user.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(await screen.findByText("3 de 3 productos")).toBeTruthy();
});
