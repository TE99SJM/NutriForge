import { FormEvent, useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, CatalogEntry, FoodDetail } from "../api";

type Cat = { id: number; name: string };
const QUICK = ["energy_kcal", "fat", "saturated_fat", "trans_fat", "cholesterol", "sodium", "carbohydrate", "fiber",
  "total_sugars", "added_sugars", "protein", "vitamin_d", "calcium", "iron", "potassium"];

export default function CustomFood() {
  const { id } = useParams();
  const nav = useNavigate();
  const [catalog, setCatalog] = useState<CatalogEntry[]>([]);
  const [cats, setCats] = useState<Cat[]>([]);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [state, setState] = useState("unknown");
  const [basis, setBasis] = useState<"per_serving" | "per_100g">("per_serving");
  const [serving, setServing] = useState("");
  const [servingLabel, setServingLabel] = useState("serving");
  const [countable, setCountable] = useState(false);
  const [notes, setNotes] = useState("");
  const [vals, setVals] = useState<Record<string, string>>({});
  const [showAll, setShowAll] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api.get<CatalogEntry[]>("/api/nutrients").then(setCatalog);
    api.get<Cat[]>("/api/categories").then(setCats);
    if (id) {
      api.get<FoodDetail>(`/api/foods/${id}`).then((f) => {
        setName(f.name); setCategory(f.category_id ? String(f.category_id) : ""); setState(f.preparation_state);
        setNotes(f.notes || ""); setBasis("per_100g");
        const lp = f.portions.find((p) => p.origin === "label");
        if (lp) { setServing(String(lp.gram_weight)); setServingLabel(lp.modifier || "serving"); setCountable(lp.is_countable); }
        const v: Record<string, string> = {};
        f.nutrients.forEach((n) => { if (n.per_100g !== null) v[n.key] = String(n.per_100g); });
        setVals(v); setShowAll(true);
      });
    }
  }, [id]);

  const fields = useMemo(() => {
    const quick = QUICK.map((k) => catalog.find((c) => c.key === k)).filter(Boolean) as CatalogEntry[];
    return showAll ? [...quick, ...catalog.filter((c) => !QUICK.includes(c.key))] : quick;
  }, [catalog, showAll]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const nutrients: Record<string, { value: number } | null> = {};
    Object.entries(vals).forEach(([k, v]) => { nutrients[k] = v.trim() === "" ? null : { value: Number(v) }; });
    const body = {
      name, category_id: category ? Number(category) : null, preparation_state: state, notes: notes || null,
      basis, serving_grams: serving ? Number(serving) : null, serving_label: servingLabel, serving_countable: countable,
      entry: "label", nutrients,
    };
    try {
      const f = id ? await api.put<FoodDetail>(`/api/foods/${id}`, body) : await api.post<FoodDetail>("/api/foods", body);
      nav(`/food/${f.id}`);
    } catch (e2) { setErr((e2 as Error).message); }
  }

  return (
    <section>
      <h1>{id ? "Edit custom ingredient" : "Add a custom ingredient"}</h1>
      <p className="muted">Copy values from a Nutrition Facts label or another trusted source. Leave a field blank if it is not listed — blank means unknown, and NutriForge will never treat it as zero. Enter 0 only when the label says 0.</p>
      <form onSubmit={submit} className="form">
        <label>Name<input required value={name} onChange={(e) => setName(e.target.value)} /></label>
        <div className="row wrap">
          <label>Category<select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">None</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
          <label>State<select value={state} onChange={(e) => setState(e.target.value)}>
            <option value="raw">Raw</option><option value="cooked">Cooked</option><option value="unknown">Not stated / as sold</option>
          </select></label>
        </div>
        <fieldset>
          <legend>Values are</legend>
          <label className="inline"><input type="radio" checked={basis === "per_serving"} onChange={() => setBasis("per_serving")} /> per serving (as on a label)</label>
          <label className="inline"><input type="radio" checked={basis === "per_100g"} onChange={() => setBasis("per_100g")} /> per 100 g</label>
          <div className="row wrap">
            <label>Serving size (g){basis === "per_serving" && " *"}<input type="number" inputMode="decimal" min="0.1" step="any" required={basis === "per_serving"} value={serving} onChange={(e) => setServing(e.target.value)} /></label>
            <label>Serving name<input value={servingLabel} onChange={(e) => setServingLabel(e.target.value)} placeholder="bar, slice, cup" /></label>
            <label className="inline"><input type="checkbox" checked={countable} onChange={(e) => setCountable(e.target.checked)} /> Countable item (eaten whole)</label>
          </div>
        </fieldset>
        <fieldset>
          <legend>Nutrients</legend>
          <div className="nut-grid">
            {fields.map((c) => (
              <label key={c.key}>{c.name} <span className="muted">({c.unit})</span>
                <input type="number" inputMode="decimal" min="0" step="any" placeholder="unknown" value={vals[c.key] ?? ""}
                  onChange={(e) => setVals({ ...vals, [c.key]: e.target.value })} />
              </label>
            ))}
          </div>
          <button type="button" className="ghost" onClick={() => setShowAll(!showAll)}>{showAll ? "Show label nutrients only" : "Show all nutrients"}</button>
        </fieldset>
        <label>Notes<textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} /></label>
        {err && <p className="error">{err}</p>}
        <button type="submit" className="primary">{id ? "Save changes" : "Save ingredient"}</button>
      </form>
    </section>
  );
}
