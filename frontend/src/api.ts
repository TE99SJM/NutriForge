export type Val = { value: number; provenance: string } | null;
export type FoodSummary = {
  id: number; fdc_id: number | null; name: string; data_type: string; category: string | null;
  category_id: number | null; preparation_state: string; preparation_method: string | null;
  state_basis: string; is_custom: boolean; is_current: boolean; completeness_core: number;
  per_100g: Record<string, Val>;
};
export type NutrientRow = {
  key: string; name: string; group: string; unit: string; parent: string | null;
  status: "present" | "zero" | "missing"; per_100g: number | null; amount: number | null;
  provenance: string | null; source_nutrient_ids: string | null;
};
export type Portion = {
  id: number; label: string; amount: number; unit_name: string | null; modifier: string | null;
  description: string | null; gram_weight: number; is_countable: boolean; origin: string;
};
export type FoodDetail = FoodSummary & {
  ndb_number: string | null; publication_date: string | null; notes: string | null;
  source: { key: string; dataset: string; release: string | null; license: string | null; citation: string | null; url: string | null } | null;
  usda_url: string | null; aliases: { id: number; alias: string; origin: string }[];
  portions: Portion[]; nutrients: NutrientRow[];
  raw_nutrients: { nutrient_id: number; name: string; unit: string; amount: number; data_points: number | null; origin: string }[];
};
export type CatalogEntry = { key: string; name: string; group: string; unit: string; parent: string | null; direction: string; core: boolean; notes: string };

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* keep status text */ }
    throw new Error(msg);
  }
  return r.status === 204 ? (undefined as T) : r.json();
}

export const api = {
  get: <T,>(p: string, q?: Record<string, string | number | boolean | undefined | null>) => {
    const u = new URLSearchParams();
    Object.entries(q || {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") u.set(k, String(v)); });
    const qs = u.toString();
    return req<T>(qs ? `${p}?${qs}` : p);
  },
  post: <T,>(p: string, body?: unknown) => req<T>(p, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T,>(p: string, body: unknown) => req<T>(p, { method: "PUT", body: JSON.stringify(body) }),
  del: (p: string) => req<void>(p, { method: "DELETE" }),
};

export function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return "—";
  if (v === 0) return "0";
  const a = Math.abs(v);
  const d = a >= 100 ? 0 : a >= 10 ? 1 : digits;
  return v.toLocaleString(undefined, { maximumFractionDigits: d });
}

export const STATE_LABEL: Record<string, string> = { raw: "Raw", cooked: "Cooked", unknown: "State not stated" };
export const PROV_LABEL: Record<string, string> = {
  measured: "USDA measured", alternate_id: "USDA (equivalent method)", unit_converted: "Unit-converted",
  derived: "Derived (official formula)", lower_bound: "Lower bound", approximation: "Approximation",
  label: "Label entry", user: "User entry",
};
export const DATASET_LABEL: Record<string, string> = {
  sr_legacy_food: "SR Legacy", foundation_food: "Foundation", custom: "Custom",
};

const COMPARE_KEY = "nf.compare";
export function getCompare(): number[] {
  try { return JSON.parse(localStorage.getItem(COMPARE_KEY) || "[]"); } catch { return []; }
}
export function setCompare(ids: number[]) {
  localStorage.setItem(COMPARE_KEY, JSON.stringify(ids.slice(0, 6)));
  window.dispatchEvent(new Event("nf-compare"));
}
export function toggleCompare(id: number) {
  const c = getCompare();
  setCompare(c.includes(id) ? c.filter((x) => x !== id) : [...c, id].slice(-6));
}
