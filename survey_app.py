"""Dairy Farm Management & Resiliency Questionnaire - Simulated Response Dashboard (Streamlit)
Wording of every question and answer option is taken verbatim from the project questionnaire
(Dairy_Questionnaire_Final_DRAFT_2026_Updated.docx). The 45 responses are SIMULATED from the Resiliency Index dashboard farms
(see 'Data & Assumptions'). No predictive module."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

HERE = Path(__file__).parent
st.set_page_config(page_title="Dairy Questionnaire Responses | Simulated Dashboard", page_icon="🐄", layout="wide")

SCHEMA = json.load(open(HERE / "survey_schema.json", encoding="utf-8"))
STRATS = ["Conventional", "AMS/Robotics", "Organic", "Raw milk", "Beef-on-dairy"]        # Section 3 options, verbatim
SCOL = {"Conventional": "#5B6770", "AMS/Robotics": "#0072B2", "Organic": "#009E73", "Raw milk": "#E69F00", "Beef-on-dairy": "#CC4C2E"}
NO_FARMS = "no farms in this selection"
WEAK, STABLE, STRONG = "#C8553D", "#E0A526", "#2F8F5B"
PAL = ["#1F6F8B", "#E69F00", "#009E73", "#CC4C2E", "#7B5EA7", "#56B4E9", "#8C8C8C", "#D55E9A", "#B7A25B"]
CRIT = [i["question"] for i in SCHEMA if i["table"] == 4]
CTYPE = {i["question"]: i["type"] for i in SCHEMA if i["table"] == 4}
CWEIGHT = {i["question"]: float(i["weight_example"].strip("%")) / 100 for i in SCHEMA if i["table"] == 4}

st.markdown("""<style>
.block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1500px;}
h1 {font-size: 1.7rem !important; margin-bottom: .1rem;}
.subtitle {color:#5B6770; margin-bottom:.8rem; font-size:.95rem;}
.small-note {color:#5B6770; font-size:.82rem;}
div[data-testid="stMetric"] {background:#F3F6F8; border-radius:10px; padding:.6rem .8rem;}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load():
    return pd.read_csv(HERE / "Dairy_Survey_Simulated_Responses.csv"), pd.read_excel(HERE / "Dairy_Survey_Simulated_Responses.xlsx", sheet_name="Codebook")


RAW, CODEBOOK = load()


def C(section, q):                                   # column name from section + verbatim question text
    return f"{section} | {q}"


S1, S2, S2B, S3, S4, S5, S5A, S6, S6A, S7 = ("SECTION 1", "SECTION 2", "SECTION 2B", "SECTION 3", "SECTION 4", "SECTION 5", "SECTION 5A", "SECTION 6", "SECTION 6A", "SECTION 7")
D = RAW.copy()
D["farm"] = D["Respondent (farm ID)"]; D["state"] = D[C(S1, "State")]; D["strat"] = D[C(S3, "Current strategy")]
D["size"] = D["Dashboard | Size class"].map({"Small": "Small (<100 cows)", "Mid-sized": "Mid-sized (100-499 cows)"})
D["ri"] = D["Dashboard | RI 2025"]

# ------------------------------------------------------------------ sidebar
sb = st.sidebar
sb.header("Filters")
f_state = sb.multiselect("State", ["Texas", "Wisconsin", "California"], default=["Texas", "Wisconsin", "California"])
f_strat = sb.multiselect("Current strategy (Section 3)", STRATS, default=STRATS)
f_size = sb.multiselect("Farm size", ["Small (<100 cows)", "Mid-sized (100-499 cows)"], default=["Small (<100 cows)", "Mid-sized (100-499 cows)"])
sb.header("RI status cut-offs")
ri_weak = sb.number_input("RI: weak below", value=1.70, step=0.05)
ri_strong = sb.number_input("RI: strong from", value=2.00, step=0.05)
use_exact = sb.checkbox("Use exact $ where the respondent gave it", value=True, help="Otherwise every financial item uses the midpoint of the range ticked.")
sel = D[D.state.isin(f_state) & D.strat.isin(f_strat) & D["size"].isin(f_size)].copy()
if sel.empty:
    st.warning("No farms match the filters - widen the selection in the sidebar.")
    st.stop()
_dc, _pc = C(S1, "Digital recordkeeping (herd/production/finance)"), C(S2B, "Applied for state/federal programs (AMMP, EQIP, REAP)? any")
sel["_dig"] = np.where(sel[_dc].str.startswith("Yes"), "Yes — software: ______", "No")
sel["_prog"] = np.where(sel[_pc].str.startswith("Yes"), "Yes — which: ______", sel[_pc])
sel["status"] = np.where(sel.ri < ri_weak, "Weak", np.where(sel.ri >= ri_strong, "Strong", "Stable"))

st.title("Dairy Farm Management & Resiliency Questionnaire - Simulated Responses")
st.markdown('<div class="subtitle">USDA NIFA A1601 &nbsp;|&nbsp; 45 simulated respondents (one per Resiliency Index dashboard farm: Texas, Wisconsin, California) &nbsp;|&nbsp; '
            'Questions and answer options are verbatim from the questionnaire &nbsp;|&nbsp; RO1 Financial resiliency, RO2 Farmer preference / MCDA, RO3 Decision-support tool</div>', unsafe_allow_html=True)

_k = [0]


def show(fig, h=360, legend=True):
    _k[0] += 1
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), template="simple_white", font=dict(family="sans-serif", size=12, color="#1B2A33"),
                      legend_title_text="", showlegend=legend)
    st.plotly_chart(fig, width="stretch", key=f"c{_k[0]}")


def counts_note():
    cnt = sel.strat.value_counts().reindex(STRATS).fillna(0).astype(int)
    st.markdown('<div class="small-note">Farms in the current selection - ' + " &nbsp;|&nbsp; ".join(f"{s}: {n}" if n else f"{s}: {NO_FARMS}" for s, n in cnt.items()) + "</div>", unsafe_allow_html=True)


def ylabels():
    cnt = sel.strat.value_counts().reindex(STRATS).fillna(0).astype(int)
    return [f"{s} (n={n})" if n else f"{s} ({NO_FARMS})" for s, n in cnt.items()]


def options_of(table, q):
    for i in SCHEMA:
        if i["table"] == table and i["question"] == q and i.get("options"):
            return [o for o in i["options"]]
    return None


def stacked(col, opts=None, multi=False, title=None, h=330, pct=True):
    """100% stacked bars by current strategy for one questionnaire item. All five strategies always shown."""
    ser = sel[["strat", col]].dropna()
    if multi:
        ser = ser.assign(a=ser[col].str.split("; ")).explode("a")
    else:
        ser = ser.assign(a=ser[col].astype(str))
    ans = [o for o in (opts or []) if o in set(ser.a)] or sorted(ser.a.unique())
    extra = [a for a in ser.a.unique() if a not in ans]
    ans += extra
    n_by = sel.strat.value_counts().reindex(STRATS).fillna(0)
    fig = go.Figure()
    for j, a in enumerate(ans):
        vals = []
        for s in STRATS:
            c = (ser[(ser.strat == s) & (ser.a == a)]).shape[0]
            vals.append(100 * c / n_by[s] if (pct and n_by[s]) else (c if not pct else 0))
        fig.add_trace(go.Bar(y=ylabels(), x=vals, name=a, orientation="h", marker_color=PAL[j % len(PAL)], hovertemplate="%{y}<br>" + a + ": %{x:.0f}" + ("%" if pct else "") + "<extra></extra>"))
    fig.update_layout(barmode="stack" if not multi else "group", legend=dict(orientation="h", y=-0.12, yanchor="top", x=0))
    fig.update_yaxes(categoryorder="array", categoryarray=ylabels()[::-1], title="", automargin=True)
    fig.update_xaxes(title=None, ticksuffix="%" if pct else "", range=[0, 100] if (pct and not multi) else None)
    if title: st.markdown(f"**{title}**" + ("" if pct else " (number of farms)") )
    show(fig, h)


def num_box(col, label, h=330):
    fig = go.Figure()
    for s in STRATS:
        d = sel[sel.strat == s][col].dropna()
        fig.add_trace(go.Box(x=[s] * len(d) if len(d) else [s], y=d if len(d) else [None], name=s if len(d) else f"{s} ({NO_FARMS})", marker_color=SCOL[s], boxpoints="all", jitter=.4, pointpos=0))
    fig.update_xaxes(categoryorder="array", categoryarray=STRATS); fig.update_yaxes(title=label)
    show(fig, h, False)


# ------------------------------------------------------------------ financial estimates from the questionnaire ranges
EDGES = {"Milk volume produced (cwt/year)": [10000, 25000, 50000, 100000], "Average milk price received ($/cwt)": [16, 19, 22, 25], "Total farm assets": [250e3, 500e3, 1e6, 2e6],
         "Total current assets": [25e3, 50e3, 100e3, 250e3], "Total liabilities (all debt)": [100e3, 300e3, 600e3, 1e6], "Total current liabilities": [25e3, 50e3, 100e3, 200e3],
         "Gross farm revenue (total output)": [250e3, 500e3, 1e6, 2e6], "Total operating expenses": [200e3, 400e3, 800e3, 1.5e6], "Annual depreciation": [10e3, 25e3, 50e3, 100e3],
         "Total debt payments made this year": [10e3, 30e3, 60e3, 120e3], "Income & property taxes paid": [5e3, 15e3, 30e3], "Value of unpaid family/owner labor": [20e3, 40e3, 70e3],
         "Net farm income": [0, 25e3, 75e3, 150e3]}


def mid_of(q, label):
    o = options_of(1, q); e = EDGES[q]; k = o.index(label)
    if q == "Net farm income":
        return {0: -15e3, 1: 12.5e3, 2: 50e3, 3: 112.5e3, 4: 200e3}[k]
    if k == 0: return e[0] / 2
    if k == len(o) - 1: return e[-1] * 1.5
    return (e[k - 1] + e[k]) / 2


@st.cache_data
def estimates(use_exact_flag: bool) -> pd.DataFrame:
    out = pd.DataFrame({"farm": D.farm})
    for q in EDGES:
        rng_col, ex_col = C(S2, f"{q} | Check the range that applies"), C(S2, f"{q} | Exact $ (optional)")
        mids = D[rng_col].map(lambda x: mid_of(q, x))
        out[q] = np.where(use_exact_flag & D[ex_col].notna(), D[ex_col], mids)
    out["exact_items"] = D[C(S2, "Total farm assets | Exact $ (optional)")].notna()
    A, L, CA, CL = out["Total farm assets"], out["Total liabilities (all debt)"], out["Total current assets"], out["Total current liabilities"]
    rev, opx, dep, tax, unp = out["Gross farm revenue (total output)"], out["Total operating expenses"], out["Annual depreciation"], out["Income & property taxes paid"], out["Value of unpaid family/owner labor"]
    out["Current ratio (liquidity)"] = CA / CL
    out["Equity ratio (solvency)"] = (A - L) / A
    out["Debt coverage ratio (repayment capacity)"] = (out["Net farm income"] + dep) / out["Total debt payments made this year"]
    out["Operating expense ratio"] = opx / rev
    out["Net farm income ratio"] = out["Net farm income"] / rev
    out["RI (from questionnaire)"] = (rev + A) / (opx + dep + tax + unp + L)
    return out


EST = estimates(use_exact)
sel = sel.merge(EST.drop(columns=["exact_items"]), on="farm", how="left")
sel["status_q"] = np.where(sel["RI (from questionnaire)"] < ri_weak, "Weak", np.where(sel["RI (from questionnaire)"] >= ri_strong, "Strong", "Stable"))

# ------------------------------------------------------------------ COPRAS
def perf_matrix(df):
    rows = {}
    for s in STRATS:
        d = df[df.strat == s]
        rows[s] = [np.nan if d.empty else np.mean([d[C(S5, f"{c} | Q{q}")].mean() for q in (1, 2, 3)]) for c in CRIT]
    return pd.DataFrame(rows, index=CRIT).T


def rating_matrix(df):
    return pd.DataFrame({s: [df[df.strat == s][C(S4, f"{c} | Your rating")].mean() for c in CRIT] for s in STRATS}, index=CRIT).T


def copras(X, w, types):
    X = X.dropna(); Xn = X.div(X.sum(axis=0), axis=1) * w
    sp = Xn[[c for c in CRIT if types[c] == "Benefit"]].sum(axis=1); sm = Xn[[c for c in CRIT if types[c] == "Cost"]].sum(axis=1)
    q = sp + sm.sum() / (sm * (1 / sm).sum())
    return pd.DataFrame({"S+ (benefit)": sp, "S- (cost)": sm, "Q": q, "Utility (%)": 100 * q / q.max()}).sort_values("Q", ascending=False)


tabs = st.tabs(["Overview", "Response Explorer", "Farm Profile (S1)", "Financials (S2)", "Behavior & Strategy (S2B, S3)", "MCDA & COPRAS (S4, S5, S5A)", "Tool, Health & Follow-up (S6, S6A, S7)", "Data & Assumptions"])

# ================================================================== OVERVIEW
with tabs[0]:
    m = st.columns(5)
    m[0].metric("Respondents", f"{len(sel)} of 45")
    m[1].metric("Weak RI (2025)", f"{(sel.status == 'Weak').sum()} of {len(sel)}")
    ex = sel[C(S3, "Considered exiting dairy farming (past 2 yrs)?")]
    m[2].metric("Considered exiting", f"{(ex != 'No').mean() * 100:.0f}%")
    tl = sel[C(S6, "Likelihood to use a free R-Shiny decision tool")]
    m[3].metric("Likely to use R-Shiny tool", f"{tl.isin(['Very likely', 'Likely']).mean() * 100:.0f}%")
    m[4].metric("Mean RI 2025", f"{sel.ri.mean():.2f}")
    a, b = st.columns(2)
    with a:
        st.markdown("**Respondents by state and current strategy**")
        piv = sel.groupby(["state", "strat"]).size().unstack(fill_value=0).reindex(index=["Texas", "Wisconsin", "California"], columns=STRATS).fillna(0)
        fig = px.imshow(piv, text_auto=True, aspect="auto", color_continuous_scale="Blues", labels=dict(color="Farms"))
        fig.update_xaxes(tickangle=-20)
        show(fig, 320, False); counts_note()
    with b:
        st.markdown("**Resiliency Index status (dashboard, 2025) by current strategy**")
        stacked_df = sel.groupby(["strat", "status"]).size().unstack(fill_value=0).reindex(index=STRATS, columns=["Weak", "Stable", "Strong"]).fillna(0)
        fig = go.Figure()
        for stt, col in (("Weak", WEAK), ("Stable", STABLE), ("Strong", STRONG)):
            fig.add_trace(go.Bar(y=ylabels(), x=stacked_df[stt].values, name=stt, orientation="h", marker_color=col))
        fig.update_layout(barmode="stack"); fig.update_yaxes(categoryorder="array", categoryarray=ylabels()[::-1]); fig.update_xaxes(title="farms")
        show(fig, 320); counts_note()
    st.markdown("**Does financial status (RI) go with what farmers say?**")
    a, b = st.columns(2)
    with a:
        stacked_q = sel.copy(); stacked_q["_"] = stacked_q["status"]
        fig = go.Figure()
        for ans in ["Yes, seriously", "Yes, briefly considered", "No"]:
            vals = [100 * ((stacked_q.status == stt) & (stacked_q[C(S3, "Considered exiting dairy farming (past 2 yrs)?")] == ans)).sum() / max((stacked_q.status == stt).sum(), 1) for stt in ["Weak", "Stable", "Strong"]]
            fig.add_trace(go.Bar(y=[f"{stt} (n={(stacked_q.status == stt).sum()})" for stt in ["Weak", "Stable", "Strong"]], x=vals, name=ans, orientation="h"))
        fig.update_layout(barmode="stack"); fig.update_xaxes(title="% of farms", range=[0, 100])
        st.markdown("**Considered exiting dairy farming (past 2 yrs)? - by RI status**")
        show(fig, 300)
    with b:
        st.markdown("**Delayed/canceled an investment due to economic uncertainty (past 2 yrs)? - by RI status**")
        col = C(S2B, "Delayed/canceled an investment due to economic uncertainty (past 2 yrs)?")
        fig = go.Figure()
        for ans in ["Yes", "No"]:
            fig.add_trace(go.Bar(y=[f"{stt} (n={(sel.status == stt).sum()})" for stt in ["Weak", "Stable", "Strong"]],
                                 x=[100 * ((sel.status == stt) & (sel[col] == ans)).sum() / max((sel.status == stt).sum(), 1) for stt in ["Weak", "Stable", "Strong"]], name=ans, orientation="h"))
        fig.update_layout(barmode="stack"); fig.update_xaxes(title="% of farms", range=[0, 100])
        show(fig, 300)

# ================================================================== RESPONSE EXPLORER
with tabs[1]:
    st.markdown("**Response Explorer** - pick any questionnaire item; the chart shows how answers split by current strategy. Question and option wording is verbatim.")
    secs = {"SECTION 1": 0, "SECTION 2B": 2, "SECTION 3": 3, "SECTION 5A": 7, "SECTION 6": 8, "SECTION 6A": 9, "SECTION 7": 10}
    sec = st.selectbox("Section", list(secs))
    items = [i for i in SCHEMA if i["table"] == secs[sec] and i.get("options")]
    qi = st.selectbox("Question", [i["question"] for i in items])
    it = next(i for i in items if i["question"] == qi)
    col = C(sec, qi)
    multi = qi in ("Top cost pressures, past 12 mo. (select up to 3)", "Additional enterprises")
    opts = [o for o in it["options"]]
    if sec == "SECTION 5A":
        opts = ["No change"] + [f"Yes → new top choice: {s}" for s in STRATS]
    if any("______" in o for o in opts):
        opts = [o for o in opts if "______" not in o]
    stacked(col, opts, multi=multi, title=qi, h=380, pct=not multi)
    counts_note()
    if multi: st.caption("Multi-select item: bars show the number of farms choosing each option.")

# ================================================================== FARM PROFILE
with tabs[2]:
    a, b = st.columns(2)
    with a:
        st.markdown("**Herd size (milking cows)**"); num_box(C(S1, "Herd size (milking cows)"), "Milking cows"); counts_note()
    with b:
        stacked(C(S1, "Ownership structure"), options_of(0, "Ownership structure"), title="Ownership structure")
    a, b, c = st.columns(3)
    with a: stacked(C(S1, "Operator age (Farmer)"), options_of(0, "Operator age (Farmer)"), title="Operator age (Farmer)", h=300)
    with b: stacked(C(S1, "Years of operating this farm"), options_of(0, "Years of operating this farm"), title="Years of operating this farm", h=300)
    with c: stacked(C(S1, "Land tenure"), options_of(0, "Land tenure"), title="Land tenure", h=300)
    a, b, c = st.columns(3)
    with a: stacked(C(S1, "% household income from dairy"), options_of(0, "% household income from dairy"), title="% household income from dairy", h=300)
    with b: stacked(C(S1, "FTE (full-time equivalent labor) (incl. family)"), options_of(0, "FTE (full-time equivalent labor) (incl. family)"), title="FTE (full-time equivalent labor) (incl. family)", h=300)
    with c: stacked(C(S1, "Succession plan for the next generation"), options_of(0, "Succession plan for the next generation"), title="Succession plan for the next generation", h=300)
    a, b, c = st.columns(3)
    with a: stacked(C(S1, "Average hourly wage, hired labor"), options_of(0, "Average hourly wage, hired labor"), title="Average hourly wage, hired labor", h=300)
    with b: stacked(C(S1, "Labor shortages (past 2 yrs)"), options_of(0, "Labor shortages (past 2 yrs)"), title="Labor shortages (past 2 yrs)", h=300)
    with c: stacked("_dig", ["Yes — software: ______", "No"], title="Digital recordkeeping (herd/production/finance)", h=300)
    st.markdown("**Herd beyond milking cows** - mean head per farm")
    hb = pd.DataFrame({k: sel.groupby("strat")[C(S1, f"Herd beyond milking cows | {k}")].mean().reindex(STRATS) for k in ("Dry cows", "Heifers", "Calves")})
    fig = go.Figure()
    for k, colr in zip(hb.columns, PAL):
        fig.add_trace(go.Bar(x=ylabels(), y=hb[k].values, name=k, marker_color=colr))
    fig.update_layout(barmode="group"); fig.update_xaxes(categoryorder="array", categoryarray=ylabels()); fig.update_yaxes(title="head per farm")
    show(fig, 320); counts_note()
    st.caption("Land tenure affects eligibility for some strategies, e.g., organic certification requires 120 grazing days/year, which needs secure pasture access.")

# ================================================================== FINANCIALS
with tabs[3]:
    st.markdown("**Section 2 - Balance sheet & income statement data (DBA inputs), most recent completed year (simulated from the 2025 dashboard run)**")
    q = st.selectbox("Financial item", list(EDGES))
    a, b = st.columns(2)
    with a:
        stacked(C(S2, f"{q} | Check the range that applies"), options_of(1, q), title=f"{q} - range ticked", h=340)
        counts_note()
    with b:
        st.markdown(f"**{q} - exact value (optional column), farms that filled it in**")
        ex_col = C(S2, f"{q} | Exact $ (optional)")
        fig = go.Figure()
        for s in STRATS:
            d = sel[sel.strat == s][ex_col].dropna()
            fig.add_trace(go.Box(x=[s] * len(d) if len(d) else [s], y=d if len(d) else [None], name=s if len(d) else f"{s} (none filled in)", marker_color=SCOL[s], boxpoints="all", jitter=.4, pointpos=0))
        fig.update_xaxes(categoryorder="array", categoryarray=STRATS)
        show(fig, 340, False)
        st.caption(f"{sel[ex_col].notna().sum()} of {len(sel)} farms in the selection filled in the optional exact-$ column.")
    st.markdown("**Measures the research team calculates from these answers** (liquidity, solvency, repayment capacity, Resiliency Index)")
    st.caption("RI = (Total output + Farms' asset) / (Operating expenses + Depreciation + Tax + Unpaid labor + Liabilities), as in the proposal. Open-ended ranges use 1.5 x the top edge, the lowest range half its upper edge; "
               "the exact $ is used where given (sidebar toggle).")
    ms = ["Current ratio (liquidity)", "Equity ratio (solvency)", "Debt coverage ratio (repayment capacity)", "Operating expense ratio", "Net farm income ratio", "RI (from questionnaire)"]
    tb = sel.groupby("strat")[ms].mean().reindex(STRATS)
    tb.insert(0, "Farms", sel.groupby("strat").size().reindex(STRATS).fillna(0).astype(int))
    nf = tb["Farms"]; tb = tb.drop(columns="Farms").round(2).astype(object).where(lambda d: d.notna(), "n/a").astype(str)
    tb.insert(0, "Farms in selection", [f"0 ({NO_FARMS})" if n == 0 else str(n) for n in nf])
    st.dataframe(tb, width="stretch")
    a, b = st.columns(2)
    with a:
        st.markdown("**RI estimated from the questionnaire vs RI in the dashboard (2025)**")
        fig = go.Figure()
        lo, hi = float(min(sel.ri.min(), sel["RI (from questionnaire)"].min())) - .05, float(max(sel.ri.max(), sel["RI (from questionnaire)"].max())) + .05
        fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", line=dict(color="#9AA5AD", dash="dash"), name="equal", showlegend=False))
        for s in STRATS:
            d = sel[sel.strat == s]
            fig.add_trace(go.Scatter(x=d.ri, y=d["RI (from questionnaire)"], mode="markers", name=s if len(d) else f"{s} ({NO_FARMS})", marker=dict(color=SCOL[s], size=9), text=d.farm))
        fig.update_xaxes(title="RI in dashboard, 2025"); fig.update_yaxes(title="RI from questionnaire answers")
        show(fig, 360); counts_note()
    with b:
        st.markdown("**Weak / Stable / Strong: dashboard vs questionnaire estimate**")
        cm = pd.crosstab(sel.status, sel.status_q).reindex(index=["Weak", "Stable", "Strong"], columns=["Weak", "Stable", "Strong"], fill_value=0)
        fig = px.imshow(cm, text_auto=True, color_continuous_scale="Blues", labels=dict(x="Status from questionnaire answers", y="Status in dashboard"), aspect="auto")
        show(fig, 360, False)
        st.caption(f"Same status in {int(np.trace(cm.values))} of {len(sel)} farms.")
    stacked(C(S2, "2-yr financial trend:"), ["Improved", "Stable", "Declined", "Losses - viability at risk"], title="2-yr financial trend:", h=300)

# ================================================================== BEHAVIOR & STRATEGY
with tabs[4]:
    st.markdown("**Section 2B - Financial management behavior**")
    a, b, c = st.columns(3)
    with a: stacked(C(S2B, "How often do you review farm financial performance?"), options_of(2, "How often do you review farm financial performance?"), title="How often do you review farm financial performance?", h=300)
    with b: stacked(C(S2B, "Work with a financial advisor or consultant?"), ["Yes", "No"], title="Work with a financial advisor or consultant?", h=300)
    with c: stacked(C(S2B, "Biggest constraint to capital investment"), options_of(2, "Biggest constraint to capital investment"), title="Biggest constraint to capital investment", h=300)
    prog = C(S2B, "Applied for state/federal programs (AMMP, EQIP, REAP)? any")
    stacked("_prog", ["Yes — which: ______", "No", "Not aware of these programs"], title="Applied for state/federal programs (AMMP, EQIP, REAP)? any", h=300)
    st.markdown("**Section 3 - Economic pressures, strategy & technology**")
    a, b = st.columns(2)
    with a: stacked(C(S3, "Top cost pressures, past 12 mo. (select up to 3)"), options_of(3, "Top cost pressures, past 12 mo. (select up to 3)"), multi=True, title="Top cost pressures, past 12 mo. (select up to 3)", h=380, pct=False)
    with b: stacked(C(S3, "Effect of severe weather on costs (past 3 yrs)"), options_of(3, "Effect of severe weather on costs (past 3 yrs)"), title="Effect of severe weather on costs (past 3 yrs)", h=380)
    a, b, c = st.columns(3)
    with a: stacked(C(S3, "Precision technology use (barn sensors, ear tags etc.)"), options_of(3, "Precision technology use (barn sensors, ear tags etc.)"), title="Precision technology use (barn sensors, ear tags etc.)", h=300)
    with b: stacked(C(S3, "Top barrier to adoption (choose 1)"), options_of(3, "Top barrier to adoption (choose 1)"), title="Top barrier to adoption (choose 1)", h=300)
    with c: stacked(C(S3, "Primary feeding system"), options_of(3, "Primary feeding system"), title="Primary feeding system", h=300)
    a, b = st.columns(2)
    with a: stacked(C(S3, "Share of feed purchased vs. produced on farm"), options_of(3, "Share of feed purchased vs. produced on farm"), title="Share of feed purchased vs. produced on farm", h=300)
    with b: stacked(C(S3, "Weather impact on feed/pasture availability (past 3 yrs)"), options_of(3, "Weather impact on feed/pasture availability (past 3 yrs)"), title="Weather impact on feed/pasture availability (past 3 yrs)", h=300)
    st.markdown("**Strategy-specific items**")
    a, b, c = st.columns(3)
    with a: stacked(C(S3, "If AMS/Robotics: capital investment per robot box"), options_of(3, "If AMS/Robotics: capital investment per robot box"), title="If AMS/Robotics: capital investment per robot box", h=280)
    with b: stacked(C(S3, "If AMS/Robotics: number of units"), options_of(3, "If AMS/Robotics: number of units"), title="If AMS/Robotics: number of units", h=280)
    with c: stacked(C(S3, "If AMS/Robotics: primary benefit observed"), options_of(3, "If AMS/Robotics: primary benefit observed"), title="If AMS/Robotics: primary benefit observed", h=280)
    a, b, c = st.columns(3)
    with a: stacked(C(S3, "If Organic: status"), options_of(3, "If Organic: status"), title="If Organic: status", h=280)
    with b: stacked(C(S3, "If Organic: primary motivation"), options_of(3, "If Organic: primary motivation"), title="If Organic: primary motivation", h=280)
    with c: stacked(C(S3, "If Beef-on-dairy: calf disposition"), options_of(3, "If Beef-on-dairy: calf disposition"), title="If Beef-on-dairy: calf disposition", h=280)
    stacked(C(S3, "Is raw milk sale legal in your state?"), options_of(3, "Is raw milk sale legal in your state?"), title="Is raw milk sale legal in your state?", h=300)
    st.caption("AMS question applies only if AMS/Robotics is selected above; otherwise mark N/A. Raw milk legality varies by state and screens Section 5 feasibility. "
               "'If Organic: status' has no N/A option, so it is blank for farms that are not Organic.")

# ================================================================== MCDA & COPRAS
with tabs[5]:
    st.markdown("**Section 4 - MCDA criterion importance** (rating 1 = Not important to 8 = Extremely important; for Cost-type criteria, how much it concerns the farmer)")
    rm = rating_matrix(sel)
    a, b = st.columns([1.3, 1])
    with a:
        z = rm.copy(); text = z.round(1).astype(object).where(z.notna(), "n/a")
        fig = go.Figure(go.Heatmap(z=z.values, x=CRIT, y=ylabels(), text=text.values, texttemplate="%{text}", colorscale="Blues", zmin=1, zmax=8, colorbar=dict(title="Mean rating")))
        fig.update_yaxes(autorange="reversed"); fig.update_xaxes(tickangle=-25)
        st.markdown("**Mean rating by criterion and current strategy**")
        show(fig, 340, False); counts_note()
    with b:
        mr = sel[[C(S4, f"{c} | Your rating") for c in CRIT]].mean(); mr.index = CRIT
        wdev = mr / mr.sum()
        fig = go.Figure()
        fig.add_trace(go.Bar(y=CRIT, x=[CWEIGHT[c] * 100 for c in CRIT], orientation="h", name="Weight (e.g.) in questionnaire", marker_color="#9AA5AD"))
        fig.add_trace(go.Bar(y=CRIT, x=wdev.values * 100, orientation="h", name="Weight implied by respondents' ratings", marker_color="#1F6F8B"))
        fig.update_layout(barmode="group", legend=dict(orientation="h", y=-0.18)); fig.update_xaxes(title="%"); fig.update_yaxes(autorange="reversed")
        st.markdown("**Criterion weights: questionnaire example vs respondents**")
        show(fig, 340)
    st.markdown("**Cross-check A - Top 3 priorities (how often each criterion was named, rank 1 counts 3 points, rank 2 counts 2, rank 3 counts 1)**")
    pts = pd.Series(0.0, index=CRIT)
    for rk, p in (("1 (most important)", 3), ("2", 2), ("3", 1)):
        pts = pts.add(sel[C(S4, f"Cross-check A- Top 3 priorities: {rk}")].value_counts().reindex(CRIT).fillna(0) * p, fill_value=0)
    fig = px.bar(x=pts.index, y=pts.values, labels=dict(x="", y="points"), color_discrete_sequence=["#1F6F8B"])
    show(fig, 280, False)

    st.markdown("**Section 5 - COPRAS performance scoring** (each farm scored only the practice marked as its Current Strategy; the three answers per criterion are averaged, 1-5)")
    pm = perf_matrix(sel)
    txt = pm.round(2).astype(object).where(pm.notna(), "n/a")
    fig = go.Figure(go.Heatmap(z=pm.values, x=CRIT, y=ylabels(), text=txt.values, texttemplate="%{text}", colorscale="Blues", zmin=1, zmax=5, colorbar=dict(title="Mean score")))
    fig.update_yaxes(autorange="reversed"); fig.update_xaxes(tickangle=-25)
    st.markdown("**COPRAS performance matrix (mean of Q1-Q3 per criterion, by practice group)**")
    show(fig, 340, False); counts_note()
    st.markdown("**COPRAS ranking of the practices**")
    wsrc = st.radio("Criterion weights", ["Weights implied by respondents' Section 4 ratings (current selection)", "Example weights printed in the questionnaire"], horizontal=True)
    w = np.array([wdev[c] for c in CRIT]) if wsrc.startswith("Weights implied") else np.array([CWEIGHT[c] for c in CRIT]); w = w / w.sum()
    X = perf_matrix(sel)
    if X.dropna().shape[0] >= 2:
        res = copras(X, w, CTYPE).reset_index().rename(columns={"index": "Practice"})
        res.insert(0, "Rank", range(1, len(res) + 1))
        missing = [s for s in STRATS if s not in set(res.Practice)]
        fig = go.Figure(go.Bar(y=res.Practice, x=res["Utility (%)"], orientation="h", marker_color=[SCOL[s] for s in res.Practice], text=[f"{v:.1f}%" for v in res["Utility (%)"]], textposition="outside"))
        for s in missing: fig.add_annotation(y=s, x=0, text=NO_FARMS, showarrow=False, xanchor="left", font=dict(color="#8A96A0"))
        fig.add_trace(go.Bar(y=missing, x=[0] * len(missing), orientation="h", marker_color=[SCOL[s] for s in missing], showlegend=False, hoverinfo="skip"))
        fig.update_yaxes(categoryorder="array", categoryarray=STRATS[::-1], title=""); fig.update_xaxes(title="Utility degree N (%) = Q / Qmax x 100", range=[0, 115])
        a, b = st.columns([1.2, 1])
        with a: show(fig, 320, False)
        with b:
            st.dataframe(res.round(4).set_index("Rank"), width="stretch")
        st.caption("COPRAS: weighted normalised values d = w x / sum(x); S+ sums the Benefit criteria, S- the Cost criteria (Total Price, Inherent Risk); Q = S+ + sum(S-) / (S- x sum(1/S-)). Higher Q = better practice.")
        sbest = sel[C(S6, "Overall, which single strategy offers the BEST long-term resilience for your farm?")].value_counts()
        st.markdown("**Check against Section 6: 'Overall, which single strategy offers the BEST long-term resilience for your farm?'**")
        st.dataframe(sbest.rename("Farms").to_frame().T, width="stretch")
        st.caption(f"Top COPRAS practice in this selection: {res.Practice.iloc[0]}. 'Automation' in Section 6 corresponds to AMS/Robotics.")
    else:
        st.info(f"COPRAS needs at least two practices with farms in the selection ({NO_FARMS} for the others). Widen the sidebar filters.")
    st.markdown("**Section 5A - What-if price scenarios**: would your top-ranked strategy change?")
    q5 = [i["question"] for i in SCHEMA if i["table"] == 7]
    for qq in q5:
        stacked(C(S5A, qq), ["No change"] + [f"Yes → new top choice: {s}" for s in STRATS], title=qq, h=330)

# ================================================================== TOOL, HEALTH, FOLLOW-UP
with tabs[6]:
    st.markdown("**Section 6 - Decision support tool & outlook**")
    a, b = st.columns(2)
    with a: stacked(C(S6, "Likelihood to use a free R-Shiny decision tool"), options_of(8, "Likelihood to use a free R-Shiny decision tool"), title="Likelihood to use a free R-Shiny decision tool", h=320)
    with b: stacked(C(S6, "Most valuable tool feature (choose 1)"), options_of(8, "Most valuable tool feature (choose 1)"), title="Most valuable tool feature (choose 1)", h=320)
    a, b = st.columns(2)
    with a: stacked(C(S6, "Primary 5-year goal"), options_of(8, "Primary 5-year goal"), title="Primary 5-year goal", h=320)
    with b: stacked(C(S6, "Overall, which single strategy offers the BEST long-term resilience for your farm?"), options_of(8, "Overall, which single strategy offers the BEST long-term resilience for your farm?"),
                    title="Overall, which single strategy offers the BEST long-term resilience for your farm?", h=320)
    a, b = st.columns(2)
    with a: stacked(C(S6, "How do you typically evaluate a new investment?"), options_of(8, "How do you typically evaluate a new investment?"), title="How do you typically evaluate a new investment?", h=320)
    with b: stacked(C(S6, "Primary response to economic uncertainty"), options_of(8, "Primary response to economic uncertainty"), title="Primary response to economic uncertainty", h=320)
    st.markdown("**Free-text answers (one line each)**")
    ft = sel[["farm", "strat", C(S6, "Why? (one line used as a check against your COPRAS ranking above)"), C(S6, "Greatest challenge today (one line)")]].rename(
        columns={"farm": "Farm", "strat": "Current strategy"})
    st.dataframe(ft, hide_index=True, width="stretch", height=260)
    st.markdown("**Section 6A - Animal welfare, health & biosecurity risk**")
    for qs in (["Welfare protocols or certifications in place?", "Avian influenza (H5N1) concern/outbreak in herd (past 2 yrs)", "Concerned about New World Screwworm / emerging pests?"],
               ["Most common health challenge", "Vaccination program reviewed", "AI-based health monitoring (sensors for rumination, temperature, activity)?"]):
        cols = st.columns(3)
        for cc, qq in zip(cols, qs):
            with cc: stacked(C(S6A, qq), options_of(9, qq), title=qq, h=300)
    st.caption("Animal health and biosecurity events feed the \"production risk\" and \"institutional & financial risk\" categories used in the Dairy Business Analysis.")
    st.markdown("**Section 7 - Follow-up participation, dissemination & consent**")
    a, b = st.columns(2)
    with a: stacked(C(S7, "Willing to join a follow-up interview & farm visit ($50)?"), options_of(10, "Willing to join a follow-up interview & farm visit ($50)?"), title="Willing to join a follow-up interview & farm visit ($50)?", h=300)
    with b: stacked(C(S7, "Preferred way to receive your performance results"), options_of(10, "Preferred way to receive your performance results"), title="Preferred way to receive your performance results", h=300)
    st.caption("Contact name and phone/email are left empty in this simulated dataset (no personal data).")

# ================================================================== DATA & ASSUMPTIONS
with tabs[7]:
    st.subheader("Data & Assumptions")
    st.markdown("""
**What this is.** One simulated questionnaire response per dashboard farm (45 farms: Texas, Wisconsin, California; small and mid-sized; five strategies).
The Word questionnaire is the ground truth: every question, answer option and header is copied verbatim into the dataset (column headers read `SECTION | question`).
These are **simulated** answers, not survey data.

**Taken from the Resiliency Index dashboard (2025 run, the most recent completed year):** state, herd size, current strategy, Section 2 financial items
(milk volume and price, assets, liabilities, current assets/liabilities, revenue, operating expenses, depreciation, debt payments, unpaid labor, net farm income), the 2-yr trend,
hired-labor cost (drives the wage / N/A answer), robot count (from herd size), and the Section 5A what-if answers (based on each farm's state-level mean RI by strategy under a -15% milk price, +20% calf price or +20% feed cost shock).

**Simulated with fixed seed 20261130 (assumptions):** operator age, years operating, ownership, tenure, household income share, FTE, succession, enterprises, labor and welfare items, Section 2B behavior,
cost pressures (weighted by each farm's feed share, labor cost, interest burden), technology and feeding system, Section 4 ratings (strategy-specific tendencies plus noise), Section 5 scores (strategy-specific profile,
Cost Effectiveness and ROI shifted by the farm's RI relative to its strategy peers), Section 6/6A outlook, health and follow-up items. Weak-RI farms are more likely to have considered exiting or delayed investments.
Taxes are simulated (0.6% of land value + 12% of positive net farm income). About 65% of farms fill the optional exact-$ column. Contact name and phone/email are left blank.
Raw milk legality is answered by state law (Texas Yes, California Yes, Wisconsin No; 15% of non-raw-milk farms answer Unsure).
""")
    st.markdown("**Responses (filtered)**")
    show_cols = ["Respondent (farm ID)"] + [c for c in RAW.columns if c != "Respondent (farm ID)"]
    view = RAW[RAW["Respondent (farm ID)"].isin(sel.farm)][show_cols]
    st.dataframe(view, hide_index=True, width="stretch", height=380)
    st.markdown("**Codebook** - every column, its section, the verbatim question and where the answer comes from")
    st.dataframe(CODEBOOK, hide_index=True, width="stretch", height=300)
    d1, d2, d3 = st.columns(3)
    d1.download_button("Responses (.xlsx)", (HERE / "Dairy_Survey_Simulated_Responses.xlsx").read_bytes(), "Dairy_Survey_Simulated_Responses.xlsx")
    d2.download_button("Responses (.csv)", view.to_csv(index=False).encode("utf-8-sig"), "Dairy_Survey_Simulated_Responses.csv", "text/csv")
    d3.download_button("Questionnaire (.docx, unchanged)", (HERE / "Dairy_Questionnaire_Final_DRAFT_2026_Updated.docx").read_bytes(), "Dairy_Questionnaire_Final_DRAFT_2026_Updated.docx")
