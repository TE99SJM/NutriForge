"""Solver comparison spike for NutriForge (research only, not application code).

Builds one realistic daily-plan MILP from USDA SR Legacy data and solves it with
several open-source solver stacks. Measures wall time, objective, and whether
repeated solves return identical quantities (determinism).

Usage: python research/solver_spike.py /path/to/FoodData_Central_sr_legacy_food_csv_2018-04
"""
import csv, sys, time, json, collections

SR = sys.argv[1]
CATS = {"1": "dairy_egg", "5": "poultry", "9": "fruit", "11": "veg", "12": "nuts", "13": "beef",
        "15": "fish", "16": "legume", "20": "grain", "10": "pork", "4": "fats"}
# canonical nutrients (FDC nutrient.id) with adult male 31-50 targets from NASEM 2019 tables
MICRO = {1106: 900, 1162: 90, 1114: 15, 1109: 15, 1185: 120, 1165: 1.2, 1166: 1.3, 1167: 16,
         1175: 1.3, 1190: 400, 1178: 2.4, 1170: 5, 1180: 550, 1087: 1000, 1089: 8, 1090: 420,
         1091: 700, 1092: 3400, 1095: 11, 1098: 0.9, 1101: 2.3, 1103: 55}
UL_TOTAL = {1087: 2500, 1089: 45, 1095: 40, 1103: 400, 1101: 11, 1091: 4000, 1098: 10}  # copper UL 10 mg
KCAL, PROT, FAT, CARB, FIB, SOD = 1008, 1003, 1004, 1005, 1079, 1093
NEEDED = set(MICRO) | {KCAL, PROT, FAT, CARB, FIB, SOD}

foods = {}
for r in csv.DictReader(open(f"{SR}/food.csv")):
    d = r["description"].lower()
    if r["food_category_id"] in CATS and ("raw" in d or "cooked" in d or "roasted" in d) \
            and "babyfood" not in d and "frozen" not in d:
        foods[r["fdc_id"]] = {"name": r["description"], "cat": CATS[r["food_category_id"]], "n": {}}
for r in csv.DictReader(open(f"{SR}/food_nutrient.csv")):
    f = foods.get(r["fdc_id"])
    if f is not None and int(r["nutrient_id"]) in NEEDED:
        f["n"][int(r["nutrient_id"])] = float(r["amount"]) / 100.0  # per gram
# keep foods with complete core data so the spike compares solvers, not missing-data handling
foods = {k: v for k, v in foods.items() if all(n in v["n"] for n in (KCAL, PROT, FAT, CARB))}
per_cat = collections.defaultdict(list)
for k in sorted(foods, key=lambda k: foods[k]["name"]):
    per_cat[foods[k]["cat"]].append(k)
ids = [k for c in sorted(per_cat) for k in per_cat[c][:40]]
EGG = next(k for k in ids if foods[k]["name"].startswith("Egg, whole, raw, fresh"))
print(f"candidate foods: {len(ids)}; egg={EGG}", file=sys.stderr)

W_MICRO, W_MACRO, W_ING = 0.5, 0.3, 0.2
pref = {k: (90 if foods[k]["cat"] in ("beef", "dairy_egg") else 50) for k in ids}
E_REF, P_LO, P_HI = 2600.0, 120.0, 200.0
SEG = [(0.5, 1.0), (0.5, 0.6)]  # concave reward: first half of target worth more than second half


def build(m):
    """m: adapter with var(lb,ub,integer,name), add(expr_terms, lo, hi), obj(terms)."""
    x, y, s = {}, {}, {}
    obj = []
    for k in ids:
        if k == EGG:
            cnt = m.var(0, 6, True, f"n_{k}")
            x[k] = [(50.0, cnt)]
            y[k] = None
        else:
            xv = m.var(0, 400, False, f"x_{k}"); yv = m.var(0, 1, True, f"y_{k}")
            m.add([(1, xv), (-30, yv)], 0, None); m.add([(1, xv), (-400, yv)], None, 0)
            x[k] = [(1.0, xv)]; y[k] = yv
    m.add([(1, y[k]) for k in ids if y[k] is not None], None, 12)

    def total(nid):
        return [(c * foods[k]["n"].get(nid, 0.0), v) for k in ids for c, v in x[k] if foods[k]["n"].get(nid, 0.0)]
    m.add(total(KCAL), E_REF * 0.95, E_REF * 1.05)
    for nid, ul in UL_TOTAL.items():
        m.add(total(nid), None, ul)
    m.add(total(SOD), None, 2300)
    wsum = len(MICRO)
    for nid, tgt in MICRO.items():
        segs = []
        for j, (width, slope) in enumerate(SEG):
            sv = m.var(0, width, False, f"s_{nid}_{j}")
            segs.append(sv); obj.append((W_MICRO * slope / wsum, sv))
        # sum(segments) * target <= nutrient total
        m.add([(c, v) for c, v in total(nid)] + [(-tgt, sv) for sv in segs], 0, None)
    # macro: protein range and fiber target as normalized deviations
    for nid, lo, hi, w in ((PROT, P_LO, P_HI, 0.6), (FIB, 38, 70, 0.4)):
        dlo = m.var(0, None, False, f"dlo_{nid}"); dhi = m.var(0, None, False, f"dhi_{nid}")
        m.add(total(nid) + [(1, dlo)], lo, None); m.add(total(nid) + [(-1, dhi)], None, hi)
        obj += [(-W_MACRO * w / lo, dlo), (-W_MACRO * w / lo, dhi)]
    for k in ids:
        p = (pref[k] - 50) / 50.0
        if p:
            for c, v in x[k]:
                obj.append((W_ING * p * c * foods[k]["n"][KCAL] / E_REF, v))
    m.obj(obj)
    return x


class HighsAdapter:
    def __init__(self):
        import highspy
        self.h = highspy.Highs(); self.h.setOptionValue("output_flag", False)
        self.h.setOptionValue("threads", 1); self.h.setOptionValue("random_seed", 0)
        self.h.setOptionValue("mip_rel_gap", 1e-4); self.n = 0; self.hp = highspy
        self.c = {}
    def var(self, lb, ub, integer, name):
        inf = self.hp.kHighsInf
        self.h.addVar(lb, inf if ub is None else ub)
        i = self.n; self.n += 1
        if integer: self.h.changeColIntegrality(i, self.hp.HighsVarType.kInteger)
        return i
    def add(self, terms, lo, hi):
        inf = self.hp.kHighsInf
        agg = collections.defaultdict(float)
        for c, v in terms: agg[v] += c
        idx = list(agg); val = [agg[i] for i in idx]
        self.h.addRow(-inf if lo is None else lo, inf if hi is None else hi, len(idx), idx, val)
    def obj(self, terms):
        for c, v in terms: self.c[v] = self.c.get(v, 0) + c
        self.h.changeObjectiveSense(self.hp.ObjSense.kMaximize)
        for v, c in self.c.items(): self.h.changeColCost(v, c)
    def solve(self):
        self.h.run(); sol = self.h.getSolution().col_value
        return self.h.getInfo().objective_function_value, sol


class OrtoolsAdapter:
    def __init__(self, backend):
        from ortools.linear_solver import pywraplp
        self.s = pywraplp.Solver.CreateSolver(backend); self.vars = []; self.inf = self.s.infinity()
        self.s.SetNumThreads(1)
    def var(self, lb, ub, integer, name):
        ub = self.inf if ub is None else ub
        v = self.s.IntVar(lb, ub, name) if integer else self.s.NumVar(lb, ub, name)
        self.vars.append(v); return len(self.vars) - 1
    def add(self, terms, lo, hi):
        ct = self.s.Constraint(-self.inf if lo is None else lo, self.inf if hi is None else hi)
        agg = collections.defaultdict(float)
        for c, v in terms: agg[v] += c
        for v, c in agg.items(): ct.SetCoefficient(self.vars[v], c)
    def obj(self, terms):
        o = self.s.Objective(); agg = collections.defaultdict(float)
        for c, v in terms: agg[v] += c
        for v, c in agg.items(): o.SetCoefficient(self.vars[v], c)
        o.SetMaximization()
    def solve(self):
        p = self.s.Solve()
        return self.s.Objective().Value(), [v.solution_value() for v in self.vars]


class PulpAdapter:
    def __init__(self):
        import pulp
        self.p = pulp; self.m = pulp.LpProblem("d", pulp.LpMaximize); self.vars = []
    def var(self, lb, ub, integer, name):
        v = self.m.add_variable(name, lb, ub, cat="Integer" if integer else "Continuous")
        self.vars.append(v); return len(self.vars) - 1
    def add(self, terms, lo, hi):
        e = self.p.lpSum(c * self.vars[v] for c, v in terms)
        if lo is not None: self.m += e >= lo
        if hi is not None: self.m += e <= hi
    def obj(self, terms):
        self.m += self.p.lpSum(c * self.vars[v] for c, v in terms)
    def solve(self):
        self.m.solve(self.p.HiGHS(msg=False, threads=1, gapRel=1e-4))
        return self.p.value(self.m.objective), [v.value() or 0 for v in self.vars]


def run(name, factory, reps=3):
    sols, times, objs = [], [], []
    for _ in range(reps):
        t0 = time.perf_counter(); m = factory(); x = build(m); tb = time.perf_counter()
        objv, sol = m.solve(); t1 = time.perf_counter()
        q = {k: round(sum(c * sol[v] for c, v in x[k]), 3) for k in ids}
        sols.append(q); times.append((tb - t0, t1 - tb)); objs.append(objv)
    q = sols[0]
    chosen = {foods[k]["name"]: g for k, g in q.items() if g > 0.5}
    return {"stack": name, "build_s": round(min(t[0] for t in times), 3),
            "solve_s": round(min(t[1] for t in times), 3), "objective": round(objs[0], 5),
            "deterministic": all(s == sols[0] for s in sols), "n_foods": len(chosen),
            "meal_g": dict(sorted(chosen.items(), key=lambda kv: -kv[1]))}


results = [run("highspy (HiGHS 1.x, direct)", HighsAdapter),
           run("PuLP -> HiGHS", PulpAdapter),
           run("OR-Tools pywraplp -> SCIP", lambda: OrtoolsAdapter("SCIP")),
           run("OR-Tools pywraplp -> CBC", lambda: OrtoolsAdapter("CBC"))]
print(json.dumps(results, indent=1))
