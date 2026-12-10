import { useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api, getCompare } from "./api";
import Library from "./pages/Library";
import FoodPage from "./pages/FoodPage";
import Compare from "./pages/Compare";
import CustomFood from "./pages/CustomFood";
import DataPage from "./pages/DataPage";
import Reference from "./pages/Reference";
import Planned from "./pages/Planned";

type Health = { food_total: number; offline_ready: boolean; version: string; import: { state: string; message: string | null } };

function ThemeToggle() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme || "auto");
  const next = theme === "auto" ? "dark" : theme === "dark" ? "light" : "auto";
  return (
    <button className="ghost small" aria-label={`Theme: ${theme}. Switch to ${next}`} onClick={() => {
      if (next === "auto") { delete document.documentElement.dataset.theme; localStorage.removeItem("nf.theme"); }
      else { document.documentElement.dataset.theme = next; localStorage.setItem("nf.theme", next); }
      setTheme(next);
    }}>{theme === "dark" ? "Dark" : theme === "light" ? "Light" : "Auto"} theme</button>
  );
}

const NAV = [
  { to: "/", label: "Ingredients", end: true },
  { to: "/compare", label: "Compare" },
  { to: "/custom/new", label: "Add custom" },
  { to: "/reference", label: "DRI reference" },
  { to: "/data", label: "Data & backups" },
  { to: "/generate", label: "Meal generator", soon: true },
  { to: "/plans", label: "Meal plans", soon: true },
];

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [cmp, setCmp] = useState(getCompare().length);
  const [menu, setMenu] = useState(false);
  useEffect(() => {
    const load = () => api.get<Health>("/api/health").then(setHealth).catch(() => setHealth(null));
    load();
    const t = setInterval(load, 15000);
    const onCmp = () => setCmp(getCompare().length);
    window.addEventListener("nf-compare", onCmp);
    return () => { clearInterval(t); window.removeEventListener("nf-compare", onCmp); };
  }, []);
  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand" onClick={() => setMenu(false)}>
          <img src="/favicon.svg" alt="" width={28} height={28} /> NutriForge
        </NavLink>
        <button className="ghost small menu-btn" aria-expanded={menu} onClick={() => setMenu(!menu)}>Menu</button>
        <nav className={menu ? "nav open" : "nav"} aria-label="Main">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} onClick={() => setMenu(false)}>
              {n.label}{n.to === "/compare" && cmp ? ` (${cmp})` : ""}{n.soon ? <span className="soon">planned</span> : null}
            </NavLink>
          ))}
        </nav>
        <ThemeToggle />
      </header>
      {health && health.food_total === 0 && (
        <div className="banner">No foods imported yet. Open <NavLink to="/data">Data &amp; backups</NavLink> to import USDA FoodData Central.</div>
      )}
      {health && health.import.state === "running" && <div className="banner info">Importing: {health.import.message}</div>}
      {health === null && <div className="banner warn">The NutriForge server is not responding.</div>}
      <main>
        <Routes>
          <Route path="/" element={<Library />} />
          <Route path="/food/:id" element={<FoodPage />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/custom/new" element={<CustomFood />} />
          <Route path="/custom/:id/edit" element={<CustomFood />} />
          <Route path="/reference" element={<Reference />} />
          <Route path="/data" element={<DataPage />} />
          <Route path="/generate" element={<Planned title="Meal generator" version="v0.3" text="Mathematical meal generation from your micro, macro and ingredient weights (HiGHS optimizer). The ingredient library you see now is the data foundation it will use." />} />
          <Route path="/plans" element={<Planned title="Meal plans" version="v0.5" text="Daily and weekly plans, shopping lists and plan history." />} />
          <Route path="*" element={<Planned title="Not found" version="" text="This page does not exist." />} />
        </Routes>
      </main>
      <footer className="foot">
        NutriForge {health?.version ?? ""} · Nutrient data: USDA FoodData Central (CC0). Reference values: NASEM DRIs. Not medical advice.
      </footer>
    </div>
  );
}
