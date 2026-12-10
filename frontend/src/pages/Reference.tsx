import { useEffect, useState } from "react";
import { api, CatalogEntry, fmt } from "../api";

type Stage = { key: string; label: string };
type Dri = { life_stage: string; amdr: Record<string, [number, number]>; source: string; values: { nutrient_key: string; kind: string; value: number; unit: string; scope: string | null; note: string | null }[] };

export default function Reference() {
  const [stages, setStages] = useState<Stage[]>([]);
  const [stage, setStage] = useState(localStorage.getItem("nf.stage") || "female_31_50");
  const [dri, setDri] = useState<Dri | null>(null);
  const [catalog, setCatalog] = useState<CatalogEntry[]>([]);
  useEffect(() => { api.get<Stage[]>("/api/dri/life-stages").then(setStages); api.get<CatalogEntry[]>("/api/nutrients").then(setCatalog); }, []);
  useEffect(() => { localStorage.setItem("nf.stage", stage); api.get<Dri>("/api/dri", { life_stage: stage }).then(setDri); }, [stage]);
  const keys = Array.from(new Set(dri?.values.map((v) => v.nutrient_key) || []));
  const name = (k: string) => catalog.find((c) => c.key === k)?.name ?? k;
  return (
    <section>
      <h1>Dietary Reference Intakes</h1>
      <p className="muted small">General-population reference values, not personal prescriptions. Profiles and personalised targets arrive in v0.2.</p>
      <select aria-label="Life stage" value={stage} onChange={(e) => setStage(e.target.value)}>
        {stages.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
      </select>
      {dri && (
        <>
          <div className="scroll-x">
            <table className="small">
              <thead><tr><th>Nutrient</th><th>Recommended (RDA/AI)</th><th>Upper limit (UL)</th><th>Applies to</th></tr></thead>
              <tbody>
                {keys.map((k) => {
                  const ri = dri.values.find((v) => v.nutrient_key === k && (v.kind === "RDA" || v.kind === "AI"));
                  const ul = dri.values.find((v) => v.nutrient_key === k && (v.kind === "UL" || v.kind === "CDRR"));
                  return (
                    <tr key={k}>
                      <th scope="row">{name(k)}</th>
                      <td className="num">{ri ? `${fmt(ri.value)} ${ri.unit} ${ri.kind}` : "—"}</td>
                      <td className="num">{ul ? `${fmt(ul.value)} ${ul.unit} ${ul.kind}` : "none set"}</td>
                      <td className="small">{ul?.note ?? ""}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <h2>Macronutrient ranges (AMDR, % of energy)</h2>
          <ul className="plain small">{Object.entries(dri.amdr).map(([k, [a, b]]) => <li key={k}>{name(k)}: {a}–{b}%</li>)}</ul>
          <p className="small muted">Source: {dri.source}</p>
        </>
      )}
    </section>
  );
}
