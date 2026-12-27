import { useSyncExternalStore } from "react";

const subscribe = (notify: () => void) => {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
};

/* La vista y sus filtros viven en la URL: "#/productos?buscar=sensor". */
export function useRoute() {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash);
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?");
  return { path, params: new URLSearchParams(query) };
}

export function setParam(path: string, params: URLSearchParams, key: string, value: string) {
  const next = new URLSearchParams(params);
  if (value) next.set(key, value);
  else next.delete(key);
  const query = next.toString();
  window.history.replaceState(null, "", `#/${path}${query ? `?${query}` : ""}`);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}
