import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmt, getCompare, NutrientRow, setCompare } from "../api";
import { StateBadge } from "./Library";

type CmpFood = { id: number; name: string; preparation_state: string; grams: number | null; nutrients: NutrientRow[] | null; note?: string };
type Resp = { basis: string; foods: CmpFood[]; catalog: { key: string; name: string; unit: string; group: string }[] };

export default function Compare() {
  const [ids, setIds] = useState(getCompare());
  const [basis, setBasis] = useState("100g");
  const [data, setData] = useState<Resp | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [onlyKnown, setOnlyKnown] = useState(false);

  useEffect(() => {
    if (!ids.length) { setData(null); return; }
    api.get<Resp>("/api/compare", { ids: ids.join(","), basis }).then(setData).catch((e) => setErr(e.message));
  }, [ids, basis]);

  if (!ids.length) return <section><h1>Compare</h1><p>Tick “Compare” on up to six foods in the <Link to="/">ingredient library</Link>.</p></section>;
  const val = (f: CmpFood, k: string) => f.nutrients?.find((n) => n.key === k);
  const rows = (data?.catalog || []).filter((c) => !onlyKnown || data!.foods.every((f) => val(f, c.key)?.status !== "missing"));

  return (
    <section>
      <h1>Compare</h1>
      <div className="filters">
        <select aria-label="Basis" value={basis} onChange={(e) => setBasis(e.target.value)}>
          <option value="100g">Per 100 g</option>
          <option value="kcal">Per 100 kcal (nutrient density)</option>
          <option value="portion">Per first USDA portion</option>
        </select>
        <label className="small"><input type="checkbox" checked={onlyKnown} onChange={(e) => setOnlyKnown(e.target.checked)} /> Only nutrients measured for every food</label>
        <button className="ghost" onClick={() => { setCompare([]); setIds([]); }}>Clear</button>
      </div>
      {err && <p className="error">{err}</p>}
      {data && (
        <div className="scroll-x">
          <table className="compare">
            <thead>
              <tr>
                <th>Nutrient</th>
                {data.foods.map((f) => (
                  <th key={f.id}>
                    <Link to={`/food/${f.id}`}>{f.name}</Link><br /><StateBadge s={f.preparation_state} />
                    <div className="muted small">{f.grams ? `${fmt(f.grams)} g` : f.note}</div>
                    <button className="ghost small" onClick={() => { const n = ids.filter((x) => x !== f.id); setCompare(n); setIds(n); }}>Remove</button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.key}>
                  <th scope="row">{c.name} <span className="muted small">{c.unit}</span></th>
                  {data.foods.map((f) => {
                    const v = val(f, c.key);
                    return <td key={f.id} className="num">{!v || v.status === "missing" ? <span className="missing">n/a</span> : fmt(v.amount)}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
