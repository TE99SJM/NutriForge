import { useEffect, useState } from "react";
import { api } from "../api";

type Source = { key: string; dataset: string; release: string | null; archive_name: string | null; archive_sha256: string | null; url: string | null; license: string | null; citation: string | null; imported_at: string | null; food_count: number; value_count: number; is_current: boolean };
type Imports = {
  job: { state: string; dataset: string | null; message: string | null };
  allow_download: boolean; imports_dir: string; local_archives: string[];
  datasets: { key: string; archive: string; url: string }[];
  runs: { id: number; dataset: string; archive_name: string | null; status: string; message: string | null; finished_at: string | null; foods_added: number; foods_updated: number; foods_superseded: number }[];
};
type Backup = { name: string; bytes: number; modified: string };

export default function DataPage() {
  const [sources, setSources] = useState<Source[]>([]);
  const [imp, setImp] = useState<Imports | null>(null);
  const [backups, setBackups] = useState<Backup[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    api.get<Source[]>("/api/sources").then(setSources);
    api.get<Imports>("/api/imports").then(setImp);
    api.get<Backup[]>("/api/backups").then(setBackups);
  };
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (imp?.job.state !== "running") return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [imp?.job.state]);

  async function start(dataset: string) {
    try { await api.post("/api/imports", { dataset }); setMsg(`Import of ${dataset} started.`); setTimeout(load, 500); }
    catch (e) { setMsg((e as Error).message); }
  }

  return (
    <section>
      <h1>Data &amp; backups</h1>
      {msg && <p className="banner info">{msg}</p>}
      <div className="card">
        <h2>USDA FoodData Central</h2>
        <p className="small">NutriForge stores USDA data locally. After the first import it works with no internet connection. To import fully offline, copy the zip files into <code>{imp?.imports_dir}</code> first.</p>
        {imp && (
          <>
            <p className="small">Status: <b>{imp.job.state}</b>{imp.job.message ? ` — ${imp.job.message}` : ""}</p>
            <div className="actions">
              {imp.datasets.map((d) => (
                <button key={d.key} disabled={imp.job.state === "running"} onClick={() => start(d.key)}>
                  Import / update {d.key === "sr_legacy" ? "SR Legacy" : "Foundation Foods"}
                </button>
              ))}
            </div>
            <p className="small muted">Local archives: {imp.local_archives.length ? imp.local_archives.join(", ") : "none"} · Downloads {imp.allow_download ? "allowed" : "disabled"}.</p>
            <ul className="plain small">{imp.datasets.map((d) => <li key={d.key}><a href={d.url}>{d.archive}</a></li>)}</ul>
          </>
        )}
      </div>
      <div className="card">
        <h2>Imported datasets</h2>
        <div className="scroll-x">
          <table className="small">
            <thead><tr><th>Dataset</th><th>Release</th><th>Foods</th><th>Values</th><th>Imported</th><th>License</th><th>Current</th></tr></thead>
            <tbody>
              {sources.map((s) => (
                <tr key={s.key}><td>{s.dataset}</td><td>{s.release ?? "—"}</td><td className="num">{s.food_count.toLocaleString()}</td>
                  <td className="num">{s.value_count.toLocaleString()}</td><td>{s.imported_at?.slice(0, 16).replace("T", " ") ?? "—"}</td>
                  <td>{s.license}</td><td>{s.is_current ? "yes" : "no"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        {sources[0]?.citation && <p className="small muted">Citation: {sources.find((s) => s.dataset !== "custom")?.citation}</p>}
      </div>
      <div className="card">
        <h2>Import history</h2>
        <ul className="plain small">
          {imp?.runs.map((r) => (
            <li key={r.id}><b className={r.status === "failed" ? "error" : undefined}>{r.status}</b> {r.dataset} {r.archive_name ?? ""} · +{r.foods_added} new, {r.foods_updated} updated, {r.foods_superseded} superseded {r.message ? `· ${r.message}` : ""}</li>
          ))}
        </ul>
      </div>
      <div className="card">
        <h2>Backups</h2>
        <p className="small">Backups are verified copies of the whole database (foods, custom ingredients, settings). They are saved in the data folder under <code>backups/</code>; copy them to your NAS for safekeeping. Restoring is done from the command line with the app stopped (see README).</p>
        <button onClick={async () => { try { const b = await api.post<{ name: string }>("/api/backups"); setMsg(`Backup saved: ${b.name}`); load(); } catch (e) { setMsg((e as Error).message); } }}>Create backup now</button>
        <ul className="plain small">{backups.map((b) => <li key={b.name}>{b.name} · {(b.bytes / 1e6).toFixed(1)} MB · {b.modified}</li>)}</ul>
      </div>
    </section>
  );
}
