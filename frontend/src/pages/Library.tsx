import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, CatalogEntry, DATASET_LABEL, FoodSummary, fmt, getCompare, PROV_LABEL, STATE_LABEL, toggleCompare } from "../api";

type ListResp = { total: number; items: FoodSummary[] };
type Cat = { id: number; name: string; foods: number };
const PAGE = 30;

export function StateBadge({ s }: { s: string }) {
  return <span className={`badge state-${s}`}>{STATE_LABEL[s] ?? s}</span>;
}

export function Value({ v, unit }: { v: { value: number; provenance: string } | null | undefined; unit?: string }) {
  if (!v) return <span className="missing" title="Not measured in the source data">n/a</span>;
  const flag = v.provenance !== "measured" && v.provenance !== "label" && v.provenance !== "user";
  return (
    <span title={PROV_LABEL[v.provenance] ?? v.provenance} className={flag ? "approx" : undefined}>
      {fmt(v.value)}{unit ? ` ${unit}` : ""}{flag ? "*" : ""}
    </span>
  );
}

export default function Library() {
  const [sp, setSp] = useSearchParams();
  const [cats, setCats] = useState<Cat[]>([]);
  const [catalog, setCatalog] = useState<CatalogEntry[]>([]);
  const [data, setData] = useState<ListResp | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [cmp, setCmp] = useState(getCompare());
  const [qInput, setQInput] = useState(sp.get("q") ?? "");

  const params = useMemo(() => Object.fromEntries(sp.entries()), [sp]);
  const page = Number(params.page || 0);
  const nutrient = params.nutrient || "";
  const nutUnit = catalog.find((c) => c.key === nutrient)?.unit;

  useEffect(() => {
    api.get<Cat[]>("/api/categories").then(setCats).catch(() => {});
    api.get<CatalogEntry[]>("/api/nutrients").then(setCatalog).catch(() => {});
    const on = () => setCmp(getCompare());
    window.addEventListener("nf-compare", on);
    return () => window.removeEventListener("nf-compare", on);
  }, []);

  useEffect(() => {
    setLoading(true);
    const { page: _p, ...rest } = params;
    api.get<ListResp>("/api/foods", { ...rest, limit: PAGE, offset: page * PAGE })
      .then((d) => { setData(d); setErr(null); })
      .catch((e) => setErr(String(e.message || e)))
      .finally(() => setLoading(false));
  }, [params, page]);

  useEffect(() => {
    const t = setTimeout(() => { if ((sp.get("q") ?? "") !== qInput) set("q", qInput); }, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [qInput]);

  function set(k: string, v: string) {
    const n = new URLSearchParams(sp);
    if (v) n.set(k, v); else n.delete(k);
    if (k !== "page") n.delete("page");
    if (k === "nutrient" && !v && ["nutrient", "density"].includes(n.get("sort") || "")) n.delete("sort");
    setSp(n, { replace: true });
  }

  const groups = useMemo(() => {
    const g: Record<string, CatalogEntry[]> = {};
    catalog.forEach((c) => (g[c.group] ||= []).push(c));
    return g;
  }, [catalog]);

  return (
    <section>
      <h1>Ingredient library</h1>
      <div className="filters">
        <input type="search" className="grow" placeholder="Search foods (e.g. egg raw, broccoli boiled)" aria-label="Search foods"
          value={qInput} onChange={(e) => setQInput(e.target.value)} />
        <select aria-label="Category" value={params.category_id || ""} onChange={(e) => set("category_id", e.target.value)}>
          <option value="">All categories</option>
          {cats.filter((c) => c.foods).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.foods})</option>)}
        </select>
        <select aria-label="Preparation state" value={params.state || ""} onChange={(e) => set("state", e.target.value)}>
          <option value="">Raw, cooked or unstated</option>
          <option value="raw">Raw only</option>
          <option value="cooked">Cooked only</option>
          <option value="unknown">State not stated</option>
        </select>
        <select aria-label="Data source" value={params.data_type || ""} onChange={(e) => set("data_type", e.target.value)}>
          <option value="">All sources</option>
          <option value="foundation_food">USDA Foundation</option>
          <option value="sr_legacy_food">USDA SR Legacy</option>
          <option value="custom">Custom</option>
        </select>
        <select aria-label="Nutrient column" value={nutrient} onChange={(e) => set("nutrient", e.target.value)}>
          <option value="">Add a nutrient column…</option>
          {Object.entries(groups).map(([g, list]) => (
            <optgroup key={g} label={g.replace("_", " ")}>
              {list.map((c) => <option key={c.key} value={c.key}>{c.name}</option>)}
            </optgroup>
          ))}
        </select>
        <select aria-label="Sort" value={params.sort || "relevance"} onChange={(e) => set("sort", e.target.value)}>
          <option value="relevance">Sort: best match</option>
          <option value="name">Sort: name</option>
          <option value="completeness">Sort: data completeness</option>
          <option value="nutrient" disabled={!nutrient}>Sort: nutrient per 100 g</option>
          <option value="density" disabled={!nutrient}>Sort: nutrient per 100 kcal</option>
        </select>
        <select aria-label="Order" value={params.order || "desc"} onChange={(e) => set("order", e.target.value)}>
          <option value="desc">High → low</option>
          <option value="asc">Low → high</option>
        </select>
        <select aria-label="Minimum completeness" value={params.min_completeness || ""} onChange={(e) => set("min_completeness", e.target.value)}>
          <option value="">Any completeness</option>
          <option value="0.5">≥ 50% core nutrients</option>
          <option value="0.75">≥ 75% core nutrients</option>
          <option value="0.9">≥ 90% core nutrients</option>
        </select>
      </div>
      {err && <p className="error">{err}</p>}
      <p className="muted small">
        {loading ? "Loading…" : data ? `${data.total.toLocaleString()} foods` : ""} · values per 100 g · n/a = not measured (not zero) · * = converted, derived or approximated
      </p>
      <div className="cards">
        {data?.items.map((f) => (
          <article key={f.id} className="card food-card">
            <div className="card-head">
              <Link to={`/food/${f.id}`} className="food-name">{f.name}</Link>
              <label className="cmp"><input type="checkbox" checked={cmp.includes(f.id)} onChange={() => toggleCompare(f.id)} /> Compare</label>
            </div>
            <div className="meta">
              <StateBadge s={f.preparation_state} />
              <span className="badge">{DATASET_LABEL[f.data_type] ?? f.data_type}</span>
              {f.category && <span className="muted small">{f.category}</span>}
              {!f.is_current && <span className="badge warn">superseded</span>}
            </div>
            <dl className="mini">
              <div><dt>kcal</dt><dd><Value v={f.per_100g.energy_kcal} /></dd></div>
              <div><dt>Protein</dt><dd><Value v={f.per_100g.protein} unit="g" /></dd></div>
              <div><dt>Carb</dt><dd><Value v={f.per_100g.carbohydrate} unit="g" /></dd></div>
              <div><dt>Fat</dt><dd><Value v={f.per_100g.fat} unit="g" /></dd></div>
              <div><dt>Fiber</dt><dd><Value v={f.per_100g.fiber} unit="g" /></dd></div>
              {nutrient && !["energy_kcal", "protein", "carbohydrate", "fat", "fiber"].includes(nutrient) && (
                <div className="hl"><dt>{catalog.find((c) => c.key === nutrient)?.name}</dt><dd><Value v={f.per_100g[nutrient]} unit={nutUnit} /></dd></div>
              )}
            </dl>
            <div className="bar" title={`${Math.round(f.completeness_core * 100)}% of core nutrients measured`}>
              <span style={{ width: `${f.completeness_core * 100}%` }} />
            </div>
          </article>
        ))}
      </div>
      {data && data.total > PAGE && (
        <div className="pager">
          <button disabled={page === 0} onClick={() => set("page", String(page - 1))}>Previous</button>
          <span>Page {page + 1} of {Math.ceil(data.total / PAGE)}</span>
          <button disabled={(page + 1) * PAGE >= data.total} onClick={() => set("page", String(page + 1))}>Next</button>
        </div>
      )}
    </section>
  );
}
