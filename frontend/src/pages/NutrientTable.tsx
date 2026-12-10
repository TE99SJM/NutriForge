import { NutrientRow, fmt, PROV_LABEL } from "../api";

const GROUP_LABEL: Record<string, string> = {
  energy: "Energy", macronutrient: "Macronutrients", fatty_acid: "Fats", amino_acid: "Essential amino acids",
  vitamin: "Vitamins", mineral: "Minerals", other: "Other",
};

export default function NutrientTable({ rows, showMissing }: { rows: NutrientRow[]; showMissing: boolean }) {
  const groups: Record<string, NutrientRow[]> = {};
  Object.keys(GROUP_LABEL).forEach((g) => (groups[g] = []));
  rows.forEach((r) => (groups[r.group] ||= []).push(r));
  Object.keys(groups).forEach((g) => { if (!groups[g].length) delete groups[g]; });
  return (
    <div className="ntable">
      {Object.entries(groups).map(([g, list]) => {
        const shown = showMissing ? list : list.filter((r) => r.status !== "missing");
        const missing = list.filter((r) => r.status === "missing").length;
        return (
          <section key={g}>
            <h3>{GROUP_LABEL[g] ?? g} {missing > 0 && <span className="muted small">· {missing} not measured</span>}</h3>
            <table>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.key} className={`st-${r.status}`}>
                    <th scope="row" className={r.parent ? "child" : undefined}>{r.name}</th>
                    <td className="num">
                      {r.status === "missing" ? <span className="missing">not measured</span> : `${fmt(r.amount)} ${r.unit}`}
                    </td>
                    <td className="prov">
                      {r.status === "zero" && <span className="badge zero">measured zero</span>}
                      {r.provenance && r.provenance !== "measured" && (
                        <span className="badge approx" title={`FDC nutrient ${r.source_nutrient_ids}`}>{PROV_LABEL[r.provenance] ?? r.provenance}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        );
      })}
    </div>
  );
}
