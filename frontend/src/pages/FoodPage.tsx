import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, DATASET_LABEL, FoodDetail, fmt, getCompare, NutrientRow, toggleCompare } from "../api";
import NutrientTable from "./NutrientTable";
import { StateBadge } from "./Library";

type Scaled = { grams: number; basis: string; nutrients: NutrientRow[] };

export default function FoodPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const [food, setFood] = useState<FoodDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [qty, setQty] = useState("100");
  const [unit, setUnit] = useState("g");
  const [scaled, setScaled] = useState<Scaled | null>(null);
  const [showMissing, setShowMissing] = useState(true);
  const [alias, setAlias] = useState("");
  const [pLabel, setPLabel] = useState("");
  const [pGrams, setPGrams] = useState("");
  const [inCmp, setInCmp] = useState(false);

  const load = () => api.get<FoodDetail>(`/api/foods/${id}`).then((f) => { setFood(f); setErr(null); }).catch((e) => setErr(e.message));
  useEffect(() => { load(); setUnit("g"); setQty("100"); setInCmp(getCompare().includes(Number(id))); /* eslint-disable-next-line */ }, [id]);

  useEffect(() => {
    if (!food) return;
    const q = Number(qty);
    if (!(q >= 0)) return;
    const params = unit.startsWith("p:") ? { quantity: q, portion_id: unit.slice(2) } : { quantity: q, unit };
    api.get<Scaled>(`/api/foods/${food.id}/scaled`, params).then(setScaled).catch((e) => setErr(e.message));
  }, [food, qty, unit]);

  if (err && !food) return <p className="error">{err}</p>;
  if (!food) return <p>Loading…</p>;

  async function act(f: () => Promise<unknown>) {
    try { await f(); await load(); setErr(null); } catch (e) { setErr((e as Error).message); }
  }

  return (
    <section>
      <p><Link to="/">← Ingredient library</Link></p>
      <h1>{food.name}</h1>
      <div className="meta">
        <StateBadge s={food.preparation_state} />
        {food.preparation_method && <span className="badge">{food.preparation_method}</span>}
        <span className="badge">{DATASET_LABEL[food.data_type] ?? food.data_type}</span>
        {food.category && <span className="muted">{food.category}</span>}
        {!food.is_current && <span className="badge warn">superseded by a newer USDA release</span>}
      </div>
      {err && <p className="error">{err}</p>}
      <div className="actions">
        <button onClick={() => { toggleCompare(food.id); setInCmp(!inCmp); }}>{inCmp ? "Remove from compare" : "Add to compare"}</button>
        {food.is_custom ? (
          <>
            <Link className="button" to={`/custom/${food.id}/edit`}>Edit</Link>
            <button className="danger" onClick={() => { if (confirm(`Delete ${food.name}?`)) act(async () => { await api.del(`/api/foods/${food.id}`); nav("/"); }); }}>Delete</button>
          </>
        ) : (
          <button onClick={() => act(async () => { const d = await api.post<FoodDetail>(`/api/foods/${food.id}/duplicate`); nav(`/food/${d.id}`); })}>Duplicate as custom</button>
        )}
      </div>

      <div className="two-col">
        <div>
          <div className="card">
            <h2>Amount</h2>
            <div className="row">
              <input type="number" inputMode="decimal" min="0" step="any" aria-label="Quantity" value={qty} onChange={(e) => setQty(e.target.value)} />
              <select aria-label="Unit or portion" value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="g">grams</option>
                <option value="oz">ounces</option>
                <option value="lb">pounds</option>
                <option value="kg">kilograms</option>
                {food.portions.map((p) => (
                  <option key={p.id} value={`p:${p.id}`}>
                    {(p.amount !== 1 ? `${fmt(p.gram_weight / p.amount)} g per ${p.unit_name ?? "unit"}` : `${p.label} (${fmt(p.gram_weight)} g)`)}{p.origin !== "usda" ? ` · ${p.origin}` : ""}
                  </option>
                ))}
              </select>
            </div>
            {scaled && unit !== "g" && <p className="muted small">= {fmt(scaled.grams)} g · {scaled.basis}</p>}
            <label className="small"><input type="checkbox" checked={showMissing} onChange={(e) => setShowMissing(e.target.checked)} /> Show nutrients that were not measured</label>
          </div>
          {scaled && <NutrientTable rows={scaled.nutrients} showMissing={showMissing} />}
        </div>
        <aside>
          <div className="card">
            <h2>Data completeness</h2>
            <div className="bar big"><span style={{ width: `${food.completeness_core * 100}%` }} /></div>
            <p className="small">{Math.round(food.completeness_core * 100)}% of the core nutrients tracked by NutriForge have a value for this food. Missing values are shown as “not measured” and are never treated as zero.</p>
          </div>
          <div className="card">
            <h2>Source</h2>
            {food.source ? (
              <>
                <p className="small">{food.source.citation}</p>
                <p className="small">Dataset: {food.source.dataset} {food.source.release} · License: {food.source.license}</p>
                {food.fdc_id && <p className="small">FDC ID {food.fdc_id}{food.ndb_number ? ` · NDB ${food.ndb_number}` : ""}{food.publication_date ? ` · published ${food.publication_date}` : ""}</p>}
                {food.usda_url && <p className="small"><a href={food.usda_url} target="_blank" rel="noreferrer">View on FoodData Central</a> (needs internet)</p>}
              </>
            ) : <p className="small">No source recorded.</p>}
            {food.notes && <p className="small">{food.notes}</p>}
            <p className="small">State: {food.state_basis === "user" ? "set by you" : "read from the USDA description"}.{" "}
              <select aria-label="Override preparation state" value={food.preparation_state}
                onChange={(e) => act(() => api.put(`/api/foods/${food.id}/state`, { preparation_state: e.target.value }))}>
                <option value="raw">raw</option><option value="cooked">cooked</option><option value="unknown">not stated</option>
              </select>
            </p>
          </div>
          <div className="card">
            <h2>Search names</h2>
            <div className="chips">
              {food.aliases.length === 0 && <span className="muted small">None yet.</span>}
              {food.aliases.map((a) => (
                <span key={a.id} className="chip">{a.alias}{a.origin === "user" && (
                  <button className="x" aria-label={`Remove ${a.alias}`} onClick={() => act(() => api.del(`/api/foods/${food.id}/aliases/${a.id}`))}>×</button>
                )}</span>
              ))}
            </div>
            <form className="row" onSubmit={(e) => { e.preventDefault(); if (alias.trim()) act(async () => { await api.post(`/api/foods/${food.id}/aliases`, { alias }); setAlias(""); }); }}>
              <input placeholder="Add a name you search for" value={alias} onChange={(e) => setAlias(e.target.value)} aria-label="New alias" />
              <button type="submit">Add</button>
            </form>
          </div>
          <div className="card">
            <h2>Portions</h2>
            <ul className="plain small">
              {food.portions.map((p) => <li key={p.id}>{p.label} = {fmt(p.gram_weight)} g {p.is_countable ? "· countable" : ""} {p.origin !== "usda" ? `· ${p.origin}` : ""}</li>)}
              {food.portions.length === 0 && <li className="muted">No household portions published.</li>}
            </ul>
            <form className="row" onSubmit={(e) => { e.preventDefault(); act(async () => { await api.post(`/api/foods/${food.id}/portions`, { label: pLabel, gram_weight: Number(pGrams) }); setPLabel(""); setPGrams(""); }); }}>
              <input placeholder="e.g. my bowl" value={pLabel} onChange={(e) => setPLabel(e.target.value)} aria-label="Portion name" required />
              <input type="number" inputMode="decimal" min="0.1" step="any" placeholder="grams" value={pGrams} onChange={(e) => setPGrams(e.target.value)} aria-label="Portion grams" required />
              <button type="submit">Add</button>
            </form>
          </div>
          <details className="card">
            <summary>Raw USDA values ({food.raw_nutrients.length})</summary>
            <table className="small">
              <tbody>
                {food.raw_nutrients.map((r) => <tr key={r.nutrient_id}><th scope="row">{r.name} <span className="muted">#{r.nutrient_id}</span></th><td className="num">{fmt(r.amount, 3)} {r.unit}</td></tr>)}
              </tbody>
            </table>
          </details>
        </aside>
      </div>
    </section>
  );
}
