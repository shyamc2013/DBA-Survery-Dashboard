"""Build the simulated questionnaire-response dataset (one respondent per dashboard farm, 45 farms).
Question and answer wording comes verbatim from survey_schema.json (extracted from the Word questionnaire).
Dashboard-derived answers use the 2025 values of the Vensim-equivalent engine; everything else is a seeded, documented simulation.
Run:  python3 -I build_survey_dataset.py     (needs ../engine.py and ../model_data.json)"""
import json, math, sys
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import engine as E  # noqa: E402

SEED = 20261130
rng = np.random.default_rng(SEED)
SCHEMA = json.load(open(HERE / "survey_schema.json", encoding="utf-8"))
YEARS = list(E.YEARS)
RI_WEAK, RI_STRONG = 1.70, 2.00          # dashboard default RI cut-offs
SHARE_P = 0.65                           # share of respondents who also fill the optional exact-$ column

# ---------------------------------------------------------------- schema lookup
def S(table, question):
    for it in SCHEMA:
        if it["table"] == table and it["question"] == question:
            return it
    raise KeyError((table, question))

def opts(table, question): return S(table, question)["options"]

def pick(options, w):
    w = np.asarray(w, float); return options[rng.choice(len(options), p=w / w.sum())]

def binned(v, edges, options): return options[int(np.searchsorted(edges, v, side="right"))]

# ---------------------------------------------------------------- dashboard base data (2025 = most recent completed year)
out = E.simulate({}, None)
i25, i24 = YEARS.index(2025), YEARS.index(2024)
g = lambda k, i=i25: out[k][0][i]
F = E.BASE_FARM
farms = E.FARMS
TYPE2Q = {"Conventional": "Conventional", "Robotic milking": "AMS/Robotics", "Organic": "Organic", "Raw milk": "Raw milk", "Beef-on-dairy": "Beef-on-dairy"}
STRATS = list(TYPE2Q.values())
ri25, ri24 = g("ri"), g("ri", i24)
nfi25, nfi24 = g("net_farm_income"), g("net_farm_income", i24)
cur_liab = g("operating_loan") + g("term_debt") / F["amort_years"] + g("operating_expenses") * F["pay_days"] / 365
cur_assets = g("current_ratio") * cur_liab
interest, principal = g("interest"), g("principal")
land_value_total = g("land")
tax = 0.006 * land_value_total * rng.uniform(.8, 1.2, 45) + 0.12 * np.maximum(nfi25, 0) * rng.uniform(.7, 1.3, 45)
unpaid = g("family_living")

# scenario RIs for Section 5A (shocks begin 2025; RI read in 2027)
SCEN = {"milk": dict(milk_mult=0.85), "calf": dict(calf_mult=1.20), "feed": dict(feed_mult=1.20)}
i27 = YEARS.index(2027)
base27 = E.simulate({"shock_start": 2025}, None, keep=["ri"])["ri"][0][i27]
scen27 = {k: E.simulate({"shock_start": 2025, **v}, None, keep=["ri"])["ri"][0][i27] for k, v in SCEN.items()}

rows = []
for n, f in enumerate(farms):
    st_, size, herd = f["state"], f["size"], f["herd"]
    strat = TYPE2Q[f["ftype"]]; mid = size == "Mid-sized"
    r = {}
    # ======================= SECTION 1 =======================
    r[("S1", "State")] = st_
    r[("S1", "Herd size (milking cows)")] = herd
    r[("S1", "Ownership structure")] = pick(opts(0, "Ownership structure"), [.15, .30, .45, .10] if mid else [.50, .25, .15, .10])
    age = pick(opts(0, "Operator age (Farmer)"), [.10, .38, .38, .14] if mid else [.12, .30, .38, .20])
    r[("S1", "Operator age (Farmer)")] = age
    yo = opts(0, "Years of operating this farm")
    r[("S1", "Years of operating this farm")] = pick(yo, {"<35": [.25, .5, .25, 0], "35–49": [.1, .3, .45, .15], "50–64": [.03, .12, .35, .5], "65+": [.01, .04, .2, .75]}[age])
    wt = {"Texas": [.55, .25, .12, .08], "California": [.30, .25, .30, .15], "Wisconsin": [.55, .30, .10, .05]}[st_]
    if strat == "Organic": wt = [wt[0] + .15, wt[1] + .05, wt[2] - .1, wt[3] - .1]
    r[("S1", "Land tenure")] = pick(opts(0, "Land tenure"), np.maximum(wt, .01))
    r[("S1", "% household income from dairy")] = pick(opts(0, "% household income from dairy"), [.03, .10, .27, .60] if mid else [.25, .35, .25, .15])
    fw = [.85, .15, 0, 0] if herd < 50 else [.45, .5, .05, 0] if herd < 100 else [.05, .6, .35, 0] if herd < 200 else [0, .2, .65, .15] if herd < 350 else [0, 0, .35, .65]
    if strat == "AMS/Robotics": fw = fw[1:] + [0]
    r[("S1", "FTE (full-time equivalent labor) (incl. family)")] = pick(opts(0, "FTE (full-time equivalent labor) (incl. family)"), np.maximum(fw, .001))
    sw = {"<35": [.10, .25, .10, .55], "35–49": [.15, .30, .20, .35], "50–64": [.25, .35, .30, .10], "65+": [.30, .35, .30, .05]}[age]
    r[("S1", "Succession plan for the next generation")] = pick(opts(0, "Succession plan for the next generation"), sw)
    r[("S1", "Multigenerational farm?")] = "Yes" if rng.random() < (.62 if age in ("50–64", "65+") else .45) else "No"
    pc = {"Wisconsin": .60, "Texas": .50, "California": .35}[st_]; ag = .20 if strat in ("Organic", "Raw milk") else .08
    ent = [e for e, p in zip(opts(0, "Additional enterprises")[1:], [pc, .15, ag]) if rng.random() < p]
    r[("S1", "Additional enterprises")] = "; ".join(ent) if ent else "None"
    r[("S1", "Family members employed (excl. operator)?")] = "Yes" if rng.random() < (.55 if mid else .75) else "No"
    hired = F["labor_cwt"][n] * F["base_cwt"][n]
    wo = opts(0, "Average hourly wage, hired labor")
    wage_w = {"Texas": [.25, .45, .25, .05], "California": [.0, .10, .45, .45], "Wisconsin": [.10, .45, .35, .10]}[st_]
    r[("S1", "Average hourly wage, hired labor")] = wo[-1] if hired < 20000 else pick(wo[:4], np.maximum(wage_w, .01))
    shw = [.30, .35, .35] if st_ != "California" else [.20, .35, .45]
    if strat == "AMS/Robotics": shw = [.45, .35, .20]
    r[("S1", "Labor shortages (past 2 yrs)")] = pick(opts(0, "Labor shortages (past 2 yrs)"), shw)
    heif, calv = (.35, .50) if strat == "Beef-on-dairy" else (.60, .30)
    r[("S1", "Herd beyond milking cows | Dry cows")] = int(round(.15 * herd * rng.uniform(.85, 1.15)))
    r[("S1", "Herd beyond milking cows | Heifers")] = int(round(heif * herd * rng.uniform(.85, 1.15)))
    r[("S1", "Herd beyond milking cows | Calves")] = int(round(calv * herd * rng.uniform(.85, 1.15)))
    dig = rng.random() < (1.0 if strat == "AMS/Robotics" else .85 if mid else .45)
    sw_name = str(rng.choice(["DairyComp", "PCDART", "Dairy Comp 305", "Farmbrite", "QuickBooks + spreadsheet", "FarmWorks"])) if dig else ""
    if strat == "AMS/Robotics": sw_name = str(rng.choice(["Lely Horizon", "DeLaval DelPro", "GEA DairyPlan"]))
    r[("S1", "Digital recordkeeping (herd/production/finance)")] = f"Yes — software: {sw_name}" if dig else "No"
    # ======================= SECTION 2 (2025) =======================
    items2 = [("Milk volume produced (cwt/year)", g("milk_cwt")[n], [10000, 25000, 50000, 100000], 10, "cwt"),
              ("Average milk price received ($/cwt)", g("milk_price")[n], [16, 19, 22, 25], .01, "$"),
              ("Total farm assets", g("total_assets")[n], [250e3, 500e3, 1e6, 2e6], 100, "$"),
              ("Total current assets", cur_assets[n], [25e3, 50e3, 100e3, 250e3], 100, "$"),
              ("Total liabilities (all debt)", g("total_liabilities")[n], [100e3, 300e3, 600e3, 1e6], 100, "$"),
              ("Total current liabilities", cur_liab[n], [25e3, 50e3, 100e3, 200e3], 100, "$"),
              ("Gross farm revenue (total output)", g("total_output")[n], [250e3, 500e3, 1e6, 2e6], 100, "$"),
              ("Total operating expenses", g("operating_expenses")[n], [200e3, 400e3, 800e3, 1.5e6], 100, "$"),
              ("Annual depreciation", g("depreciation")[n], [10e3, 25e3, 50e3, 100e3], 100, "$"),
              ("Total debt payments made this year", (principal + interest)[n], [10e3, 30e3, 60e3, 120e3], 100, "$"),
              ("Income & property taxes paid", tax[n], [5e3, 15e3, 30e3], 100, "$"),
              ("Value of unpaid family/owner labor", unpaid[n], [20e3, 40e3, 70e3], 100, "$"),
              ("Net farm income", nfi25[n], [0, 25e3, 75e3, 150e3], 100, "$")]
    shares = rng.random() < SHARE_P
    for q, v, edges, rnd, _ in items2:
        o = opts(1, q)
        if q == "Net farm income":
            ans = o[0] if v < 0 else binned(v, edges[1:], o[1:])
        else:
            ans = binned(v, edges, o)
        r[("S2", f"{q} | Check the range that applies")] = ans
        r[("S2", f"{q} | Exact $ (optional)")] = (round(v / rnd) * rnd if rnd >= 1 else round(v, 2)) if shares else None
    tr = "Losses - viability at risk" if nfi25[n] < 0 else "Improved" if nfi25[n] > nfi24[n] * 1.10 + 1000 else "Declined" if nfi25[n] < nfi24[n] * 0.90 - 1000 else "Stable"
    r[("S2", "2-yr financial trend:")] = tr
    # ======================= SECTION 2B =======================
    weak = ri25[n] < RI_WEAK
    r[("S2B", "How often do you review farm financial performance?")] = pick(opts(2, "How often do you review farm financial performance?"), [.35, .35, .22, .08] if mid else [.15, .30, .40, .15])
    r[("S2B", "Work with a financial advisor or consultant?")] = "Yes" if rng.random() < (.65 if mid else .35) else "No"
    r[("S2B", "Delayed/canceled an investment due to economic uncertainty (past 2 yrs)?")] = "Yes" if rng.random() < (.65 if weak else .35) else "No"
    r[("S2B", "Biggest constraint to capital investment")] = pick(opts(2, "Biggest constraint to capital investment"), [.40, .22, .22, .06, .10] if weak else [.28, .20, .30, .10, .12])
    prog = ["AMMP", "EQIP"] if st_ == "California" else ["EQIP", "REAP"]
    pa = rng.random()
    r[("S2B", "Applied for state/federal programs (AMMP, EQIP, REAP)? any")] = (f"Yes — which: {rng.choice(prog)}" if pa < (.45 if mid else .30) else "No" if pa < .75 else "Not aware of these programs")
    # ======================= SECTION 3 =======================
    cp = opts(3, "Top cost pressures, past 12 mo. (select up to 3)")
    feed_share = (g("feed_cost")[n] / g("operating_expenses")[n]); int_share = interest[n] / g("total_output")[n]
    cw = np.array([2.0 + 3 * feed_share, 1.2 + 4 * hired / g("total_output")[n] * 4, 1.0, 1.7 + (1 if strat == "Raw milk" else 0), 1.2, 0.8 + 18 * int_share + (1 if weak else 0)])
    chosen = list(rng.choice(len(cp), size=3, replace=False, p=cw / cw.sum()))
    r[("S3", "Top cost pressures, past 12 mo. (select up to 3)")] = "; ".join(cp[j] for j in sorted(chosen))
    r[("S3", "Effect of severe weather on costs (past 3 yrs)")] = pick(opts(3, "Effect of severe weather on costs (past 3 yrs)"), {"Texas": [.40, .35, .15, .10], "California": [.30, .35, .20, .15], "Wisconsin": [.20, .35, .30, .15]}[st_])
    r[("S3", "Considered exiting dairy farming (past 2 yrs)?")] = pick(opts(3, "Considered exiting dairy farming (past 2 yrs)?"), [.25, .35, .40] if weak else [.04, .16, .80] if ri25[n] >= RI_STRONG else [.10, .25, .65])
    r[("S3", "Current strategy")] = strat
    ro = strat == "AMS/Robotics"
    capq = opts(3, "If AMS/Robotics: capital investment per robot box")
    r[("S3", "If AMS/Robotics: capital investment per robot box")] = pick(capq[:5], [.02, .08, .30, .45, .15]) if ro else "N/A"
    units = math.ceil(herd / 60)
    r[("S3", "If AMS/Robotics: number of units")] = ("1" if units == 1 else "2–3" if units <= 3 else "4+") if ro else "N/A"
    r[("S3", "If AMS/Robotics: primary benefit observed")] = pick(opts(3, "If AMS/Robotics: primary benefit observed")[:4], [.15, .45, .15, .25]) if ro else "N/A"
    r[("S3", "If Organic: status")] = pick(opts(3, "If Organic: status"), [.70, .25, .03, .02]) if strat == "Organic" else None
    r[("S3", "If Organic: primary motivation")] = pick(opts(3, "If Organic: primary motivation")[:4], [.45, .20, .15, .20]) if strat == "Organic" else "N/A"
    legal = {"Texas": "Yes", "California": "Yes", "Wisconsin": "No"}[st_]
    r[("S3", "Is raw milk sale legal in your state?")] = "Unsure" if (strat != "Raw milk" and rng.random() < .15) else legal
    r[("S3", "If Beef-on-dairy: calf disposition")] = pick(opts(3, "If Beef-on-dairy: calf disposition")[:2], [.40, .60]) if strat == "Beef-on-dairy" else "N/A"
    pt = {"AMS/Robotics": [.6, .35, .05, 0], "Conventional": [.10, .40, .30, .20]}.get(strat, [.10, .40, .30, .20])
    if mid and strat != "AMS/Robotics": pt = [.2, .5, .2, .1]
    r[("S3", "Precision technology use (barn sensors, ear tags etc.)")] = pick(opts(3, "Precision technology use (barn sensors, ear tags etc.)"), pt)
    r[("S3", "Top barrier to adoption (choose 1)")] = pick(opts(3, "Top barrier to adoption (choose 1)"), [.34, .22, .10, .14, .12, .08] if not mid else [.28, .26, .08, .16, .12, .10])
    r[("S3", "Digital recordkeeping software (if any)")] = sw_name if dig else None
    fs = {"AMS/Robotics": [.35, .0, .45, .20], "Organic": [.20, .55, .0, .25], "Raw milk": [.30, .35, .0, .35]}.get(strat, [.65, .05, .0, .30])
    r[("S3", "Primary feeding system")] = pick(opts(3, "Primary feeding system"), np.maximum(fs, .0001))
    r[("S3", "Share of feed purchased vs. produced on farm")] = pick(opts(3, "Share of feed purchased vs. produced on farm"), [.40, .35, .15, .10] if strat == "Organic" else [.10, .25, .35, .30] if feed_share > .5 else [.20, .35, .30, .15])
    r[("S3", "Weather impact on feed/pasture availability (past 3 yrs)")] = pick(opts(3, "Weather impact on feed/pasture availability (past 3 yrs)"), {"Texas": [.40, .35, .15, .10], "California": [.25, .35, .25, .15], "Wisconsin": [.15, .35, .35, .15]}[st_])
    # ======================= SECTION 4 (MCDA ratings 1-8) =======================
    CRIT = [it["question"] for it in SCHEMA if it["table"] == 4]
    base4 = {"Conventional": [6, 6, 6, 6, 5, 5, 4, 5], "AMS/Robotics": [5, 6, 5, 7, 7.5, 5, 4, 6.5], "Organic": [5.5, 5.5, 4.5, 5.5, 4, 5.5, 7, 5.5],
             "Raw milk": [4.5, 5.5, 4, 4.5, 3.5, 7, 6.5, 5.5], "Beef-on-dairy": [6, 7, 5.5, 5, 4.5, 5, 4, 5]}[strat]
    rate = np.clip(np.round(np.array(base4) + rng.normal(0, 1.1, 8) + (0.3 if weak else 0) * np.array([1, 1, 0, 1, 0, 1, 0, 0])), 1, 8).astype(int)
    for c, v in zip(CRIT, rate): r[("S4", f"{c} | Your rating")] = int(v)
    order = np.argsort(-(rate + rng.uniform(0, .5, 8)))[:3]
    for k, j in enumerate(order, 1): r[("S4", f"Cross-check A- Top 3 priorities: {['1 (most important)', '2', '3'][k - 1]}")] = CRIT[j]
    # ======================= SECTION 5 (performance scoring 1-5) =======================
    base5 = {"Conventional": [3.2, 3.1, 3.9, 3.0, 2.6, 3.0, 3.2, 3.0], "AMS/Robotics": [3.5, 3.4, 3.4, 4.1, 4.4, 3.1, 3.4, 4.1],
             "Organic": [3.4, 3.3, 3.0, 3.2, 2.5, 3.1, 4.2, 3.7], "Raw milk": [3.3, 3.4, 2.8, 2.8, 2.3, 4.1, 4.0, 3.4],
             "Beef-on-dairy": [3.7, 3.9, 3.8, 2.7, 2.8, 2.6, 3.1, 3.2]}[strat]
    peers = [m for m, ff in enumerate(farms) if TYPE2Q[ff["ftype"]] == strat]
    z = (ri25[n] - ri25[peers].mean()) / (ri25[peers].std() + 1e-9)
    for j, c in enumerate(CRIT):
        lat = base5[j] + rng.normal(0, .45) + (0.35 * np.clip(z, -1.5, 1.5) if c in ("Cost Effectiveness", "Return on Investment") else 0) + (0.3 if (c == "Total Price" and mid) else 0)
        for qn in (1, 2, 3):
            r[("S5", f"{c} | Q{qn}")] = int(np.clip(round(lat + rng.normal(0, .45)), 1, 5))
    # ======================= SECTION 5A (what-if), grounded in engine RI under each shock =======================
    r5a = {}
    for key, qtxt in (("milk", "If milk price fell 15% below today's level, would your top-ranked strategy (Section 5) change?"),
                      ("calf", "If calf/beef prices rose 20%, would your top-ranked strategy change?"),
                      ("feed", "If feed costs rose 20%, would your top-ranked strategy change?")):
        rel = scen27 / base27 if False else None
        # mean RI by questionnaire strategy within the farm's state under the shock
        sm = {s: np.mean([scen27[key][m] for m, ff in enumerate(farms) if ff["state"] == st_ and TYPE2Q[ff["ftype"]] == s]) for s in STRATS
              if any(ff["state"] == st_ and TYPE2Q[ff["ftype"]] == s for ff in farms)}
        best = max(sm, key=sm.get)
        gap = (sm[best] - sm[strat]) / sm[best] if strat in sm else 0
        pchg = .08 if best == strat else float(np.clip(.25 + 4 * gap, .25, .85))
        if rng.random() < pchg:
            alt = best if best != strat else sorted(sm, key=sm.get)[-2]
            r[("S5A", qtxt)] = f"Yes → new top choice: {alt}"
        else:
            r[("S5A", qtxt)] = "No change"
    # ======================= SECTION 6 =======================
    r[("S6", "Likelihood to use a free R-Shiny decision tool")] = pick(opts(8, "Likelihood to use a free R-Shiny decision tool"), [.30, .35, .25, .10] if mid else [.15, .30, .35, .20])
    r[("S6", "Most valuable tool feature (choose 1)")] = pick(opts(8, "Most valuable tool feature (choose 1)"), [.20, .30, .15, .20, .15])
    r[("S6", "Primary 5-year goal")] = pick(opts(8, "Primary 5-year goal"), [.10, .40, .20, .30] if weak else [.40, .40, .15, .05])
    bo = opts(8, "Overall, which single strategy offers the BEST long-term resilience for your farm?")
    own = {"AMS/Robotics": "Automation"}.get(strat, strat)
    wbest = np.array([.10] * 5 + [.10]); wbest[bo.index(own)] += .45; wbest = wbest / wbest.sum()
    best_ans = pick(bo, wbest); r[("S6", "Overall, which single strategy offers the BEST long-term resilience for your farm?")] = best_ans
    why = {"Automation": "Labor savings and steadier milk output make cash flow more predictable.", "Organic": "The price premium and stable contract demand cushion milk price swings.",
           "Raw milk": "Direct sales capture a higher price per cwt and reduce dependence on the market.", "Beef-on-dairy": "Beef-cross calf income adds a second revenue stream.",
           "Conventional": "I know the system, costs are predictable, and it is easiest to manage.", "Undecided": "I have not compared the options carefully enough yet."}[best_ans]
    r[("S6", "Why? (one line used as a check against your COPRAS ranking above)")] = why
    top = cp[sorted(chosen)[0]]
    r[("S6", "Greatest challenge today (one line)")] = {"Feed": "Feed costs keep rising faster than milk price.", "Labor": "Finding and keeping reliable labor.", "Energy/fuel": "Energy and fuel costs.",
                                                       "Milk price volatility": "Volatile milk prices make planning hard.", "Equipment/repairs": "Equipment and repair costs.", "Debt repayment": "Meeting loan payments while margins are thin."}[top]
    r[("S6", "How do you typically evaluate a new investment?")] = pick(opts(8, "How do you typically evaluate a new investment?"), [.15, .25, .35, .15, .10] if mid else [.30, .35, .12, .15, .08])
    r[("S6", "Primary response to economic uncertainty")] = pick(opts(8, "Primary response to economic uncertainty"), [.35, .20, .15, .20, .10] if weak else [.20, .08, .25, .20, .27])
    # ======================= SECTION 6A =======================
    r[("S6A", "Welfare protocols or certifications in place?")] = "Yes" if rng.random() < ({"Organic": .85, "AMS/Robotics": .75}.get(strat, .55) + (.1 if mid else 0)) else "No"
    po = {"California": .12, "Texas": .08, "Wisconsin": .03}[st_]
    h5 = "Outbreak occurred" if rng.random() < po else "Concerned, no outbreak" if rng.random() < .5 else "Not concerned"
    r[("S6A", "Avian influenza (H5N1) concern/outbreak in herd (past 2 yrs)")] = h5
    r[("S6A", "If outbreak: production losses or culling?")] = "Yes" if h5 == "Outbreak occurred" else "N/A"
    nw = {"Texas": [.35, .35, .30], "California": [.08, .22, .70], "Wisconsin": [.05, .20, .75]}[st_]
    r[("S6A", "Concerned about New World Screwworm / emerging pests?")] = pick(opts(9, "Concerned about New World Screwworm / emerging pests?"), nw)
    r[("S6A", "Most common health challenge")] = pick(opts(9, "Most common health challenge"), [.38, .17, .12, .25, .08])
    r[("S6A", "Vaccination program reviewed")] = pick(opts(9, "Vaccination program reviewed"), [.65, .25, .10] if mid else [.45, .35, .20])
    r[("S6A", "AI-based health monitoring (sensors for rumination, temperature, activity)?")] = "Yes" if strat == "AMS/Robotics" and rng.random() < .8 else pick(["Yes", "No", "Considering"], [.12, .53, .35])
    # ======================= SECTION 7 =======================
    r[("S7", "Willing to join a follow-up interview & farm visit ($50)?")] = pick(opts(10, "Willing to join a follow-up interview & farm visit ($50)?"), [.40, .25, .35])
    r[("S7", "Contact name (optional; confidential)")] = None          # no personal data is simulated
    r[("S7", "Phone or email (optional; confidential)")] = None
    r[("S7", "Preferred way to receive your performance results")] = pick(opts(10, "Preferred way to receive your performance results"), [.15, .20, .25, .30, .10])
    # ======================= dashboard link columns =======================
    r[("DASH", "Farm ID")] = f["id"]; r[("DASH", "Strategy in the Resiliency dashboard")] = f["ftype"]; r[("DASH", "Size class")] = size
    r[("DASH", "RI 2025")] = round(float(ri25[n]), 4); r[("DASH", "RI status 2025")] = "Weak" if ri25[n] < RI_WEAK else "Strong" if ri25[n] >= RI_STRONG else "Stable"
    for k, v in (("Total farm assets 2025 ($)", g("total_assets")[n]), ("Total current assets 2025 ($)", cur_assets[n]), ("Total liabilities 2025 ($)", g("total_liabilities")[n]),
                 ("Total current liabilities 2025 ($)", cur_liab[n]), ("Gross farm revenue 2025 ($)", g("total_output")[n]), ("Total operating expenses 2025 ($)", g("operating_expenses")[n]),
                 ("Annual depreciation 2025 ($)", g("depreciation")[n]), ("Debt payments 2025 ($)", (principal + interest)[n]), ("Income & property taxes 2025 ($)", tax[n]),
                 ("Unpaid family/owner labor 2025 ($)", unpaid[n]), ("Net farm income 2025 ($)", nfi25[n]), ("Milk volume 2025 (cwt)", g("milk_cwt")[n]), ("Milk price 2025 ($/cwt)", g("milk_price")[n])):
        r[("DASH", k)] = round(float(v), 2)
    rows.append(r)

# ---------------------------------------------------------------- wide table with verbatim question text in headers
cols = []
for r in rows:
    for k in r:
        if k not in cols: cols.append(k)
SEC_NAME = {"S1": "SECTION 1", "S2": "SECTION 2", "S2B": "SECTION 2B", "S3": "SECTION 3", "S4": "SECTION 4", "S5": "SECTION 5", "S5A": "SECTION 5A", "S6": "SECTION 6", "S6A": "SECTION 6A", "S7": "SECTION 7", "DASH": "Dashboard"}
col_names = [f"{SEC_NAME[s]} | {q}" for s, q in cols]
wide = pd.DataFrame([[r.get(c) for c in cols] for r in rows], columns=col_names)
wide.insert(0, "Respondent (farm ID)", [f["id"] for f in farms])

# ---------------------------------------------------------------- code book
SRC = {"S1|State": "Dashboard", "S1|Herd size (milking cows)": "Dashboard", "S3|Current strategy": "Dashboard"}
dash_derived = {"State", "Herd size (milking cows)", "Current strategy", "2-yr financial trend:", "Average hourly wage, hired labor"}
def src_of(s, q):
    if s == "DASH": return "Dashboard (engine output, 2025)"
    if s == "S2": return "Dashboard (engine output, 2025); taxes simulated" if "Income & property" in q else "Dashboard (engine output, 2025)"
    if s == "S5A": return "Dashboard scenario runs (engine) + simulated"
    if q in dash_derived or q.startswith("Herd beyond") or "If AMS/Robotics: number" in q or "capital investment per robot" in q: return "Dashboard + simulated"
    return "Simulated (assumption)"
cb = pd.DataFrame({"Column": ["Respondent (farm ID)"] + col_names,
                   "Section": ["-"] + [SEC_NAME[s] for s, q in cols], "Question / item (verbatim from questionnaire)": ["Respondent (farm ID)"] + [q for s, q in cols],
                   "Source": ["Dashboard"] + [src_of(s, q) for s, q in cols]})
long = wide.melt(id_vars=["Respondent (farm ID)"], var_name="Column", value_name="Answer").dropna(subset=["Answer"])
long = long.merge(cb[["Column", "Section", "Question / item (verbatim from questionnaire)"]], on="Column")
long = long[["Respondent (farm ID)", "Section", "Question / item (verbatim from questionnaire)", "Answer"]]

wide.to_csv(HERE / "Dairy_Survey_Simulated_Responses.csv", index=False, encoding="utf-8-sig")
json.dump({"seed": SEED, "n": len(rows), "year": 2025}, open(HERE / "dataset_meta.json", "w"))
with pd.ExcelWriter(HERE / "Dairy_Survey_Simulated_Responses.xlsx", engine="openpyxl") as xw:
    wide.to_excel(xw, "Responses", index=False); long.to_excel(xw, "Responses_long", index=False); cb.to_excel(xw, "Codebook", index=False)
print(wide.shape, long.shape)
