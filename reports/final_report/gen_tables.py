import json, re
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[2]; D = P / "app/data"; OUT = Path(__file__).resolve().parent / "tables"
import os
if os.environ.get("P053_APP_DATA"): D = Path(os.environ["P053_APP_DATA"])
if not (D / "tables.json").is_file():
    raise SystemExit(f"Result bundle not found: {D / 'tables.json'}. Run app/build_dashboard_data.py after run_all.py "
                     "(authorized data), or set P053_APP_DATA to a folder that holds it.")
t = json.loads((D / "tables.json").read_text())
def T(k):
    d = t[k]; return pd.DataFrame(d["data"], index=d["index"], columns=d["columns"])
SEL, DM, BASE, DD = "Dynamic half WML + half HML Devil", "DM2016, monthly rebalancing", "WML constant 1x", "DM2016"
def esc(s):
    s = str(s)
    for a, b in [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("μ", r"$\mu$"), ("≥", r"$\geq$"), ("−", "$-$"), ("×", r"$\times$")]:
        s = s.replace(a, b)
    return s
def fmt(v, f):
    if v is None or (isinstance(v, float) and not np.isfinite(v)): return "--"
    if isinstance(v, (bool, np.bool_)): return "Yes" if v else "No"
    if isinstance(v, str): return esc(v)
    return f.format(v).replace("-", "$-$") if f else esc(v)
def table(name, df, fmts, cols=None, align=None, bold=(), size="footnotesize", first="l"):
    cols = cols or list(df.columns)
    align = align or (first + "r" * len(cols))
    lines = [rf"\begin{{{size}}}", rf"\begin{{tabular}}{{{align}}}", r"\toprule",
             " & ".join([""] + [rf"\textbf{{{esc(c)}}}" for c in cols]) + r" \\", r"\midrule"]
    for i, r in df.iterrows():
        cells = [esc(i)] + [fmt(r[c], fmts.get(c, fmts.get("*", "{:.2f}"))) for c in df.columns]
        row = " & ".join(cells) + r" \\"
        if i in bold: row = r"\rowcolor{hl} " + row
        lines.append(row)
    lines += [r"\bottomrule", r"\end{tabular}", rf"\end{{{size}}}"]
    (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n")

h = T("I_summary.xlsx:headline_1935-2023"); s = T("I_summary.xlsx:selection_bootstrap")
x = h[["Sharpe gross", "Sharpe net", "Net return % / yr", "Volatility %", "Max drawdown %", "Turnover x / yr"]].join(s[["p adjusted (21d)", "p vs best (21d)"]]).sort_values("Sharpe net", ascending=False)
x.columns = ["SR gross", "SR net", "Return %", "Vol. %", "Max DD %", "Turnover", "Adj. p", "p vs best"]
table("tab_headline15", x, {"*": "{:.2f}", "SR gross": "{:.3f}", "SR net": "{:.3f}", "Adj. p": "{:.4f}", "p vs best": "{:.3f}", "Turnover": "{:.1f}x"}, bold=(SEL, DM))

rows = []
for per in ["1935-2023", "2006-2026", "2024-2026"]:
    hh = T(f"I_summary.xlsx:headline_{per}")
    for n, lab in [(SEL, "Momentum + value"), (DM, "Managed WML (monthly DM)"), (DD, "Daily DM2016"), (BASE, "Static WML")]:
        r = hh.loc[n]; rows.append([{"1935-2023": "1935--2023", "2006-2026": "Mar 2006--Mar 2026", "2024-2026": "Jan 2024--Mar 2026"}[per], lab, r["Sharpe net"], r["Net return % / yr"], r["Volatility %"], r["Max drawdown %"], r["Worst month %"], r["Turnover x / yr"], r["Breakeven cost bp"]])
L = [r"\begin{footnotesize}", r"\begin{tabular}{llrrrrrrr}", r"\toprule", r"\textbf{Sample} & \textbf{Strategy} & \textbf{SR net} & \textbf{Return \%} & \textbf{Vol. \%} & \textbf{Max DD \%} & \textbf{Worst mo. \%} & \textbf{Turnover} & \textbf{Breakeven bp} \\", r"\midrule"]
for i, r in enumerate(rows):
    if i and i % 4 == 0: L.append(r"\midrule")
    L.append(" & ".join([r[0] if i % 4 == 0 else "", r[1]] + [f"{r[2]:.3f}", f"{r[3]:.2f}", f"{r[4]:.2f}", f"{r[5]:.1f}", f"{r[6]:.1f}".replace("-", "$-$"), f"{r[7]:.1f}x", f"{r[8]:.0f}"]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_periods.tex").write_text("\n".join(L) + "\n")

vm = T("I_summary.xlsx:value_momentum_1935_2023").drop(columns=["Trading days"])
vm.columns = ["SR net", "Return %", "Vol. %", "Max DD %", "Worst mo. %", "Months below -10%"]
table("tab_value_control", vm, {"*": "{:.2f}", "SR net": "{:.3f}", "Months below -10%": "{:.0f}"}, bold=(SEL,))

sens = T("I_summary.xlsx:sensitivity_2006-2026").loc[[SEL, DM, DD, "BS2015", BASE]]
table("tab_sens", sens, {"*": "{:.3f}"}, bold=(SEL,))
sp = s.loc[[SEL, DM, DD, "BS2015", "cdVol", "skt: k+risk", "skt: risk x Ib"], ["net Sharpe", "p adjusted (21d)", "p adjusted (63d)", "p adjusted (252d)", "p vs best (21d)", "passes rule 3", "tie with best (rule 4)"]]
sp.columns = ["SR net", "Adj. p 21d", "Adj. p 63d", "Adj. p 252d", "p vs best", "Passes step 1", "In tie-break set"]
table("tab_pvalues", sp, {"*": "{:.4f}", "SR net": "{:.3f}", "p vs best": "{:.3f}"}, bold=(SEL,))
at = T("I_summary.xlsx:attribution"); at.columns = ["1935--2023", "2006--2026", "2024--2026"]
table("tab_attribution", at, {"*": "{:.2f}"})
rb = T("I_summary.xlsx:robustness")
L = [r"\begin{footnotesize}", r"\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}p{0.42\textwidth}X}", r"\toprule", r"\textbf{Test} & \textbf{Result for daily DM2016} \\", r"\midrule"]
for i, r in rb.iterrows(): L.append(f"{esc(i)} & {esc(r.iloc[0].replace('~', 'about ').replace('->', 'to'))} \\\\")
L += [r"\bottomrule", r"\end{tabularx}", r"\end{footnotesize}"]; (OUT / "tab_robust.tex").write_text("\n".join(L) + "\n")

au = pd.read_csv(D / "key_metric_comparison.csv"); au["differs"] = ~au["within_1e-8"].astype(bool); au["abs"] = au["change"].abs()
names = {"headline_1935-2023": "Net Sharpe, 1935--2023 (selection sample)", "headline_2006-2026": "Net Sharpe, Mar 2006--Mar 2026", "headline_2024-2026": "Net Sharpe, Jan 2024--Mar 2026",
         "selection_bootstrap": "Adjusted p-values (21/63/252-day blocks)", "capacity_candidates": "Capacity, \\$ million (1-day, 5-day)"}
src = {"headline_1935-2023": "--", "headline_2006-2026": "One-day information lag", "headline_2024-2026": "One-day information lag", "selection_bootstrap": "15-candidate family", "capacity_candidates": "One-day information lag"}
L = [r"\begin{footnotesize}", r"\begin{tabular}{lrrrl}", r"\toprule", r"\textbf{Comparison group} & \textbf{Compared} & \textbf{Identical} & \textbf{Largest diff.} & \textbf{Source of difference} \\", r"\midrule"]
for g, d in au.groupby("table", sort=False):
    mx = d.loc[d.differs, "abs"].max() if d.differs.any() else 0
    L.append(f"{names[g]} & {len(d)} & {int((~d.differs).sum())} & {'--' if mx == 0 else f'{mx:.4f}'} & {src[g]} \\\\")
L += [r"\midrule", f"Total & {len(au)} & {int((~au.differs).sum())} & & \\\\", r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]
(OUT / "tab_audit.tex").write_text("\n".join(L) + "\n")

a = pd.read_csv(D / "A_author_comparison_12_2.csv"); a.index = a.frequency.str.title() + " " + a.series
a = a[["n", "correlation", "mean_ours", "mean_author", "MAE"]]; a[["mean_ours", "mean_author", "MAE"]] *= 100
a.columns = ["Obs.", "Correlation", "Mean, ours \\%", "Mean, author \\%", "MAE \\%"]
table("tab_author", a, {"Obs.": "{:,.0f}", "Correlation": "{:.3f}", "*": "{:.3f}"})
(OUT / "tab_author.tex").write_text((OUT / "tab_author.tex").read_text().replace(r"\textbackslash{}\%", r"\%"))

b2 = pd.concat({"Author": T("B2_summary.xlsx:Daily - author").loc[["Sharpe", "Annualized volatility %", "Max log drawdown %"]],
                "Real-time": T("B2_summary.xlsx:Daily - real-time").loc[["Sharpe", "Annualized volatility %", "Max log drawdown %"]],
                "2024--26": T("B2_summary.xlsx:Daily - OOS").loc[["Sharpe", "Annualized volatility %", "Max log drawdown %"]]})
b2.index = [f"{a_}: {b_.replace(' %', ' (%)')}" for a_, b_ in b2.index]
L = [r"\begin{footnotesize}", r"\begin{tabular}{lrrrr}", r"\toprule", r" & \textbf{WML} & \textbf{BS2015} & \textbf{cdVol} & \textbf{DM2016} \\", r"\midrule"]
for i, r in b2.iterrows(): L.append(esc(i).replace("2024\\-\\-26", "2024--26") + " & " + " & ".join(f"{v:.2f}" for v in r.values) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_b2.tex").write_text("\n".join(L) + "\n")

ms = T("E_summary.xlsx:WML by market state"); ms.columns = ["Months", "Mean \\%/mo", "Crash months \\%", "Worst month \\%"]
table("tab_state", ms, {"Months": "{:.0f}", "*": "{:.2f}"})
for f_ in ["tab_state"]: (OUT / f"{f_}.tex").write_text((OUT / f"{f_}.tex").read_text().replace(r"\textbackslash{}\%", r"\%"))
w10 = T("H_summary.xlsx:worst10_flagged"); w10.index = pd.to_datetime(w10.index.astype("int64"), unit="ms").strftime("%b %Y")
w10 = w10[["WML %", "M3 probability", "M3 alarm", "M2 alarm", "panic state"]]; w10[["M3 alarm", "M2 alarm", "panic state"]] = w10[["M3 alarm", "M2 alarm", "panic state"]].map(lambda v: "Yes" if bool(v) else "No"); w10.columns = ["WML \\%", "M3 prob.", "M3 alarm", "M2 alarm", "Panic state"]
table("tab_worst10", w10, {"WML \\%": "{:.1f}", "M3 prob.": "{:.2f}"})
(OUT / "tab_worst10.tex").write_text((OUT / "tab_worst10.tex").read_text().replace(r"\textbackslash{}\%", r"\%"))

na = pd.read_csv(D / "news_auc.csv").set_index("signal"); cols = ["AUC (expected direction)", "AUC of market variance, same months"]
labels = {"mkt_sent": "Market sentiment (low)", "mkt_sent_chg": "Change in market sentiment", "mkt_neg_share": "Negative-news share", "mkt_log_n_chg": "Change in news volume",
          "los_sent": "Loser-leg sentiment", "los_sent_chg": "Loser-leg sentiment shock", "los_minus_win_sent": "Loser minus winner sentiment", "los_stories_chg": "Change in loser-leg stories",
          "s2": "Market variance (benchmark)", "WML vol": "Momentum volatility (benchmark)", "IB x s2": "Bear $\\times$ variance (benchmark)"}
nn = na[["months"] + cols[:2]].copy(); nn.index = [labels.get(i, i) for i in nn.index]; nn.columns = ["Months", "AUC", "AUC of market var., same months"][: len(nn.columns)]
L = [r"\begin{footnotesize}", r"\begin{tabular}{lrrr}", r"\toprule", " & ".join([r"\textbf{Signal}"] + [rf"\textbf{{{c}}}" for c in nn.columns]) + r" \\", r"\midrule"]
for i, r in nn.iterrows(): L.append(i + " & " + " & ".join(["{:.0f}".format(r.iloc[0])] + [("--" if not np.isfinite(v) else f"{v:.2f}") for v in r.iloc[1:]]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_news.tex").write_text("\n".join(L) + "\n")

n2 = pd.read_csv(D / "ns_auc.csv").set_index("signal"); c2 = [c for c in n2.columns if "AUC" in c]
l2 = {"lc_rebound": "Large-loser rebound vs. large winners", "lc_loser_share": "Mega-cap share of loser leg", "vol_losers": "Loser abnormal dollar volume", "vol_market": "Market abnormal dollar volume",
      "vol_losers_end": "Loser month-end volume spike", "vix": "VIX level", "vix_chg": "Change in VIX", "credit": "Baa--Treasury credit spread", "credit_chg": "Change in credit spread",
      "rate_chg": "Rising 10-year yield", "fed_chg_3m": "Federal funds, 3-month change", "s2": "Market variance (benchmark)", "WML vol": "Momentum volatility (benchmark)"}
L = [r"\begin{footnotesize}", r"\begin{tabular}{llrr}", r"\toprule", r"\textbf{Signal} & \textbf{Group} & \textbf{First month} & \textbf{AUC} \\", r"\midrule"]
for i, r in n2.iterrows(): L.append(f"{l2.get(i, esc(i))} & {esc(r['group'])} & {r['first month']} & {r[c2[0]]:.2f} \\\\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_ns.tex").write_text("\n".join(L) + "\n")

wf = pd.concat([pd.read_csv(D / "news_walk_forward.csv").assign(group="news"), pd.read_csv(D / "ns_walk_forward.csv")])
L = [r"\begin{footnotesize}", r"\begin{tabular}{lllrrr}", r"\toprule", r"\textbf{Group} & \textbf{Forecasts from} & \textbf{Model} & \textbf{Months} & \textbf{Crash months} & \textbf{OOS AUC} \\", r"\midrule"]
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]
wfx = []
for _, r in wf.iterrows(): wfx.append(f"{r['group']} & {r['forecasts from']} & {esc(r['model'])} & {r['months']} & {r['crash months']} & {r['out-of-sample AUC']:.3f} \\\\")
L = L[:5] + wfx + [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_walkforward.tex").write_text("\n".join(L) + "\n")

tc = pd.read_csv(D / "turnover_control.csv"); tc = tc[tc.strategy.str.contains("DM") & (tc.lam.isin([0.0]) | tc["chosen on design"])]
tc = tc[tc["sample"].isin(["design 2006-2015", "evaluation 2016-2026"])]
L = [r"\begin{footnotesize}", r"\begin{tabular}{llrrrrr}", r"\toprule", r"\textbf{Rule} & \textbf{Sample} & \textbf{Penalty} & \textbf{SR net 10bp} & \textbf{SR net 30bp} & \textbf{Turnover} & \textbf{Breakeven bp} \\", r"\midrule"]
seen = set()
for r in tc.itertuples():
    key = (r.strategy, r.sample, r.lam)
    if key in seen: continue
    seen.add(key)
    L.append(f"{esc(r.strategy)} & {r.sample.replace('-', '--')} & {r.lam:g} & {r[8]:.2f} & {r[10]:.2f} & {r[6]:.1f}x & {r[7]:.0f} \\\\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_turnover.tex").write_text("\n".join(L) + "\n")

lag = pd.read_csv(D / "execution_lag.csv")
lag = lag[lag.strategy.isin([DM, DD, "BS2015", "skt: mu+risk", BASE])]
L = [r"\begin{footnotesize}", r"\begin{tabular}{llrrrr}", r"\toprule", r"\textbf{Strategy} & \textbf{Sample} & \textbf{SR net, base} & \textbf{SR net, +1 day} & \textbf{Change} & \textbf{Max DD, +1 day \%} \\", r"\midrule"]
for r in lag.itertuples(): L.append(f"{esc(r.strategy)} & {r.sample.replace('-', '--')} & {r[3]:.3f} & {r[4]:.3f} & {r[5]:+.3f} & {r[7]:.1f} \\\\".replace("+-", "$-$").replace("& -", "& $-$"))
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_lag.tex").write_text("\n".join(L) + "\n")

qd = pd.read_csv(D / "quintiles_vs_deciles.csv").set_index("construction")
qd = qd[["avg. stocks in the two legs", "annual mean %", "annual vol %", "Sharpe", "max DD %", "worst month %", "months below -10%", "correlation with deciles"]]
qd.columns = ["Stocks in legs", "Mean \\%", "Vol. \\%", "Sharpe", "Max DD \\%", "Worst mo. \\%", "Months $<-10\\%$", "Corr."]
L = [r"\begin{footnotesize}", r"\begin{tabular}{lrrrrrrrr}", r"\toprule", " & ".join([r"\textbf{Construction}"] + [rf"\textbf{{{c}}}" for c in qd.columns]) + r" \\", r"\midrule"]
for i, r in qd.iterrows(): L.append(esc(i) + " & " + " & ".join([f"{r.iloc[0]:,.0f}", f"{r.iloc[1]:.1f}", f"{r.iloc[2]:.1f}", f"{r.iloc[3]:.2f}", f"{r.iloc[4]:.1f}".replace("-", "$-$"), f"{r.iloc[5]:.1f}".replace("-", "$-$"), f"{r.iloc[6]:.0f}", f"{r.iloc[7]:.2f}"]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_quintiles.tex").write_text("\n".join(L) + "\n")

k = pd.read_csv(D / "K_execution_cost_sensitivity.csv")
k = k[(k.period == "2006-2026") & (k.aum_M == 100) & (k.participation_limit.round(3) == .1) & (k.impact_coefficient == .5)].sort_values("execution_days")
L = [r"\begin{footnotesize}", r"\begin{tabular}{lrrrr}", r"\toprule", r"\textbf{Schedule} & \textbf{Linear (10 bp)} & \textbf{Temporary impact} & \textbf{Total, bp of AUM p.a.} & \textbf{Completed within cap} \\", r"\midrule"]
for r in k.itertuples(): L.append(f"{int(r.execution_days)}-day & {r.annual_linear_cost_bps_AUM_priced:.0f} & {r.annual_temporary_impact_bps_AUM_priced:.0f} & {r.annual_total_cost_bps_AUM_priced:.0f} & {r.complete_orders_within_limit_pct:.1f}\\% \\\\")
L += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_execution.tex").write_text("\n".join(L) + "\n")
print(sorted(p_.name for p_ in OUT.iterdir()))

# ===================== revision tables =====================
X = Path(__file__).resolve().parent / "extra"
NAME = {"WML constant 1x": "Static WML", "WML vol-matched": "Vol-matched WML", "WML 3-factor hedged": "WML, 3-factor hedged",
        "BS2015": "BS2015 vol scaling", "cdVol": "Downside-vol scaling (cdVol)", "DM2016": "Daily DM2016",
        "DM2016, monthly rebalancing": "Managed WML (monthly DM2016)", "DM2016 hedge + timing": "DM2016 on hedged WML",
        "skt: k+risk": "Skew-t: k + risk", "skt: mu+risk": "Skew-t: mu + risk", "skt: risk x Ib": "Skew-t: risk x bear",
        "WML + panic overlay": "WML + panic overlay", "WIN 3f-hedged, static": "Winners only, hedged",
        "WIN 3f-hedged, BS2015": "Winners only, hedged, BS2015", SEL: "Momentum + value (M3-gated 50/50)"}
def nm(i): return esc(NAME.get(i, i)).replace("mu +", r"$\mu$ +").replace("risk x bear", r"risk $\times$ bear")
def simple(name, df, colfmt, header=None, align=None, hl=(), note=None, idxname=""):
    cols = list(df.columns); align = align or ("l" + "r" * len(cols))
    L_ = [r"\begin{footnotesize}", rf"\begin{{tabular}}{{{align}}}", r"\toprule",
          " & ".join([rf"\textbf{{{idxname}}}"] + [rf"\textbf{{{c}}}" for c in (header or cols)]) + r" \\", r"\midrule"]
    for i, r in df.iterrows():
        cells = [i] + [colfmt.get(c, colfmt.get("*"))(r[c]) for c in cols]
        L_.append((r"\rowcolor{hl} " if i in hl else "") + " & ".join(cells) + r" \\")
    L_ += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]
    (OUT / f"{name}.tex").write_text("\n".join(L_) + "\n")
neg = lambda v, d=1: (f"{0.0 if round(v, d) == 0 else v:.{d}f}").replace("-", "$-$")
f2 = lambda v: neg(v, 2); f1 = lambda v: neg(v, 1); f0 = lambda v: f"{v:.0f}"; f3 = lambda v: neg(v, 3)
fx = lambda v: f"{v:.1f}x" if pd.notna(v) else "--"

# readable names in existing tables
for f_ in ["tab_headline15", "tab_pvalues", "tab_sens"]:
    s_ = (OUT / f"{f_}.tex").read_text()
    for k_ in sorted(NAME, key=len, reverse=True):
        s_ = s_.replace("\n" + esc(k_) + " &", "\n" + nm(k_) + " &").replace(r"\rowcolor{hl} " + esc(k_) + " &", r"\rowcolor{hl} " + nm(k_) + " &")
    (OUT / f"{f_}.tex").write_text(s_)
sens = T("I_summary.xlsx:sensitivity_2006-2026").loc[[SEL, DM, DD, "BS2015", BASE], ["base", "20 bp", "borrow x2", "financing 1%", "all adverse"]]
sens.index = [nm(i) for i in sens.index]
simple("tab_sens", sens, {"*": f2}, header=["Base", "20 bp", "Borrow x2", "Financing 1\\%", "All adverse"], hl=(nm(SEL),), idxname="Strategy")

ORDER = ["Static half WML (no value)", "Alarm-scaled half WML (no value)", "Static 50/50 WML + HML Devil (q = 1)",
         "Momentum + value (selected; M3-gated 50/50)", "Managed WML + HML Devil, 50/50", "Managed WML (monthly DM2016)", "Daily DM2016", "Static WML"]
LBL = {"Static half WML (no value)": "Half WML, no gating", "Alarm-scaled half WML (no value)": "Half WML, M3-gated",
       "Static 50/50 WML + HML Devil (q = 1)": "WML + value, no gating", "Momentum + value (selected; M3-gated 50/50)": "WML + value, M3-gated (selected)",
       "Managed WML + HML Devil, 50/50": "Managed WML + value", "Managed WML (monthly DM2016)": "Managed WML (monthly DM2016)",
       "Daily DM2016": "Daily DM2016", "Static WML": "Static WML"}
raw = pd.read_csv(X / "controls_raw.csv", index_col=0).loc[ORDER]; raw.index = [LBL[i] for i in raw.index]
simple("tab_controls", raw[["Sharpe", "Return %", "Vol %", "Max DD %", "Worst month %", "Months < -10%", "Turnover x/yr"]],
       {"Sharpe": f2, "Return %": f1, "Vol %": f1, "Max DD %": f1, "Worst month %": f1, "Months < -10%": f0, "Turnover x/yr": fx},
       header=["Net SR", "Mean ret. \\%", "Vol. \\%", "Max DD \\%", "Worst mo. \\%", "Mo. $<-10\\%$", "Turnover"], hl=("WML + value, M3-gated (selected)",), idxname="Strategy (1935--2023)")
rm = pd.read_csv(X / "controls_risk_matched.csv", index_col=0).loc[[o for o in ORDER if o != "Static half WML (no value)"]]; rm.index = [LBL[i] for i in rm.index]
simple("tab_riskmatched", rm[["Scale factor", "Max DD %", "Worst month %", "Months < -10%", "CVaR 5% monthly %", "Skew (monthly)", "Turnover x/yr"]],
       {"Scale factor": lambda v: f"{v:.2f}x", "Max DD %": f1, "Worst month %": f1, "Months < -10%": f0, "CVaR 5% monthly %": f1, "Skew (monthly)": f2, "Turnover x/yr": fx},
       header=["Scale", "Max DD \\%", "Worst mo. \\%", "Mo. $<-10\\%$", "CVaR 5\\% mo. \\%", "Skew (mo.)", "Turnover"], hl=("WML + value, M3-gated (selected)",), idxname="At 10\\% volatility")
tail = pd.read_csv(X / "controls_raw.csv", index_col=0).loc[["Momentum + value (selected; M3-gated 50/50)", "Managed WML + HML Devil, 50/50", "Managed WML (monthly DM2016)", "Daily DM2016", "Static WML"]]
tail.index = [LBL[i] for i in tail.index]
simple("tab_tail", tail[["Skew (monthly)", "Excess kurtosis (monthly)", "CVaR 5% monthly %", "Sortino", "Calmar"]], {"*": f2, "CVaR 5% monthly %": f1},
       header=["Skewness", "Excess kurtosis", "CVaR 5\\% \\%", "Sortino", "Calmar"], hl=("WML + value, M3-gated (selected)",), idxname="Monthly, 1935--2023")
tr = pd.read_csv(X / "turnover_per_risk.csv", index_col=0)
ties = ["DM2016", "DM2016, monthly rebalancing", "DM2016 hedge + timing", "skt: k+risk", "skt: risk x Ib", SEL]
be = T("I_summary.xlsx:headline_1935-2023")["Breakeven cost bp"]
tt = tr.loc[ties].assign(Breakeven=be.loc[ties]).sort_values("Turnover per 10% vol"); tt.index = [nm(i) for i in tt.index]
simple("tab_tiebreak", tt[["Sharpe", "Vol %", "Turnover", "Turnover per 10% vol", "Breakeven"]], {"Sharpe": f2, "Vol %": f1, "Turnover": fx, "Turnover per 10% vol": fx, "Breakeven": f0},
       header=["Net SR", "Vol. \\%", "Turnover", "Turnover at 10\\% vol", "Breakeven bp"], hl=(nm(SEL),), idxname="Tie-break set (1935--2023)")
g_ = pd.read_csv(X / "value_cost_grid.csv", index_col=0)
pv = g_.pivot(index="value turnover / month", columns="value borrow %", values="Sharpe 1935-2023")
pv.index = [f"{i:.2f}" for i in pv.index]; pv.columns = [f"{c:.1f}\\%" for c in pv.columns]
simple("tab_valuegrid", pv, {"*": f2}, idxname="Value turnover / month", header=[f"Borrow {c}" for c in pv.columns])
rb2 = pd.read_csv(X / "selected_robustness.csv", index_col=0)
rb2.index = [esc(i) for i in rb2.index]
simple("tab_selrobust", rb2, {"Sharpe 1935-2023": f2, "Vol %": f1, "Max DD %": f1, "Months < -10%": f0, "Sharpe 2006-2026": f2},
       header=["SR 1935--2023", "Vol. \\%", "Max DD \\%", "Mo. $<-10\\%$", "SR 2006--2026"], idxname="Variant", hl=(esc("Baseline: 50/50, M3-gated, HML Devil"),))
tv = pd.read_csv(X / "time_varying_costs.csv", index_col=0); tv.index = [nm(i) for i in tv.index]
simple("tab_tvcost", tv, {"*": f2}, header=["Flat 10 bp", "Schedule 75/30/10 bp", "Schedule 150/60/20 bp"], hl=(nm(SEL),), idxname="Net Sharpe, 1935--2023")
ci = pd.read_csv(X / "bootstrap_ci.csv", index_col=0)
lab = {"sel": "Momentum + value (selected)", "dm": "Managed WML (monthly DM2016)", "dd": "Daily DM2016", "base": "Static WML", "mix": "WML + value, no gating", "half": "Half WML, M3-gated",
       "sel - dd": "Selected $-$ daily DM2016", "sel - dm": "Selected $-$ managed WML", "sel - mix": "Selected $-$ WML + value, no gating (gating effect)",
       "sel - half": "Selected $-$ half WML, M3-gated (value effect)", "dm - base": "Managed WML $-$ static WML", "mix - base": "WML + value, no gating $-$ static WML"}
ci.index = [lab[i] for i in ci.index]
simple("tab_bootci", ci, {"*": f2}, header=["Estimate", "2.5\\%", "97.5\\%"], idxname="Net Sharpe, 1935--2023")
ds = pd.read_csv(X / "deflated_sharpe.csv", index_col=0); ds.index = [nm(i) for i in ds.index]
simple("tab_dsr", ds, {"*": lambda v: f"{v:.3f}"}, header=["15 trials", "50 trials", "100 trials"], idxname="Deflated Sharpe probability")
cm = pd.read_csv(X / "alarm_confusion_definitions.csv", index_col=[0, 1]).loc["monthly"]  # crash-model definition
simple("tab_confusion", cm, {"*": f0, "Precision": f2, "Recall": f2, "Base rate": f2}, header=["Months", "Alarms", "Crashes", "Hits", "False alarms", "Missed", "Precision", "Recall", "Base rate"], idxname="Sample")
mc = pd.read_csv(X / "mechanism_states.csv", index_col=0)
simple("tab_mechanism", mc, {"Months": f0, "*": f2}, header=["Months", "Corr(WML, value)", "Mean WML \\%/mo", "Mean value \\%/mo"], idxname="Market state, 1935--2026")
wv = pd.read_csv(X / "mechanism_worst10.csv", index_col=0); wv.index = [pd.Period(i, "M").strftime("%b %Y") for i in wv.index]
simple("tab_worstvalue", wv, {"*": f1}, header=["WML \\%", "HML Devil \\%"], idxname="Ten worst WML months")
# AUC with Hanley-McNeil intervals
def hm(A_, n1, n0):
    q1, q2 = A_ / (2 - A_), 2 * A_ ** 2 / (1 + A_)
    se = np.sqrt((A_ * (1 - A_) + (n1 - 1) * (q1 - A_ ** 2) + (n0 - 1) * (q2 - A_ ** 2)) / (n1 * n0)); return A_ - 1.96 * se, A_ + 1.96 * se
SAD = pd.read_csv(X / "signal_auc_definitions.csv")  # monthly = crash-model definition
na_ = SAD[SAD.file == "news"].set_index("signal")
rows = []
for s_, r in na_.iterrows():
    lo, hi = hm(r["AUC monthly"], r["crashes monthly"], r["months monthly"] - r["crashes monthly"])
    rows.append([labels.get(s_, esc(s_)), r["months monthly"], r["crashes monthly"], r["AUC monthly"], f"[{lo:.2f}, {hi:.2f}]", r["mkt var AUC monthly"]])
nn = pd.DataFrame(rows, columns=["sig", "Months", "Crashes", "AUC", "95% CI", "Market var., same months"]).set_index("sig")
simple("tab_news", nn, {"Months": f0, "Crashes": f0, "AUC": f2, "95% CI": str, "Market var., same months": f2}, header=["Months", "Crashes", "AUC", "95\\% CI", "Market var., same months"], idxname="Signal")
n2_ = SAD[SAD.file == "new_signals"].set_index("signal"); rows = []
for s_, r in n2_.iterrows():
    lo, hi = hm(r["AUC monthly"], r["crashes monthly"], r["months monthly"] - r["crashes monthly"])
    rows.append([l2.get(s_, esc(s_)), esc(r["group"]), r["months monthly"], r["crashes monthly"], r["AUC monthly"], f"[{lo:.2f}, {hi:.2f}]", r["mkt var AUC monthly"]])
nn = pd.DataFrame(rows, columns=["sig", "Group", "Months", "Crashes", "AUC", "95% CI", "Market var., same months"]).set_index("sig")
simple("tab_ns", nn, {"Group": str, "Months": f0, "Crashes": f0, "AUC": f2, "95% CI": str, "Market var., same months": f2}, header=["Group", "Months", "Crashes", "AUC", "95\\% CI", "Market var., same months"], idxname="Signal")
# B2 on a common 1935-2023 sample
b2d = pd.read_csv(P / "results/B2_strategies_daily.csv", index_col=0, parse_dates=True).loc["1935":"2023"]
rr = {}
for s_ in ["WML", "BS2015", "cdVol", "DM2016"]:
    ra = b2d[f"w_{s_}_author"].shift(1) * b2d["WML_ret"]; rt_ = b2d[f"w_{s_}_realtime"].shift(1) * b2d["WML_ret"]
    rr[s_] = {"Author scaling": ra.mean() / ra.std() * np.sqrt(252), "Real-time scaling": rt_.mean() / rt_.std() * np.sqrt(252)}
rr = pd.DataFrame(rr); simple("tab_b2common", rr, {"*": f2}, idxname="Sharpe, 1935--2023, gross")
rr.to_csv(X / "b2_common.csv")
# execution cost across fund size (5-day, 10% ADV, eta 0.5) and the 2006-2026 return reference
k_ = pd.read_csv(D / "K_execution_cost_sensitivity.csv")
k_ = k_[(k_.period == "2006-2026") & (k_.participation_limit.round(3) == .1) & (k_.impact_coefficient == .5)]
pt = k_.pivot_table(index="aum_M", columns="execution_days", values="annual_total_cost_bps_AUM_priced")
pt.index = [f"\\${int(i)}M" for i in pt.index]; pt.columns = [f"{int(c)}-day" for c in pt.columns]
simple("tab_aum", pt, {"*": f0}, idxname="Total cost, bp of AUM p.a.")
print("revision tables done")

# ---- round 3
for f_ in ["tab_periods", "tab_turnover"]:
    s_ = (OUT / f"{f_}.tex").read_text()
    s_ = s_.replace("Managed WML (monthly DM)", "Managed WML (monthly DM2016)").replace("DM2016 monthly &", "Managed WML (monthly DM2016) &")
    (OUT / f"{f_}.tex").write_text(s_)
lg = pd.read_csv(X / "execution_lag_current.csv"); lg["strategy"] = [nm(i) for i in lg.strategy]; lg["sample"] = lg["sample"].str.replace("-", "--")
lg = lg.set_index(["strategy", "sample"])
L_ = [r"\begin{footnotesize}", r"\begin{tabular}{llrrr}", r"\toprule", r"\textbf{Strategy} & \textbf{Sample} & \textbf{Net SR, base} & \textbf{Net SR, +1 day} & \textbf{Change} \\", r"\midrule"]
prev = None
for (st_, sa), r in lg.iterrows():
    L_.append(f"{st_ if st_ != prev else ''} & {sa} & {f2(r['base'])} & {f2(r['plus one day'])} & {neg(r['change'], 3)} \\\\"); prev = st_
L_ += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_lag.tex").write_text("\n".join(L_) + "\n")
dl = pd.read_csv(X / "delong.csv", index_col=0)
lab2 = {"mkt_neg_share": "Negative-news share", "mkt_sent": "Market sentiment (low)", "mkt_sent_chg": "Change in market sentiment", "los_sent_chg": "Loser-leg sentiment shock",
        "los_minus_win_sent": "Loser minus winner sentiment", "vix": "VIX level", "credit": "Credit spread", "lc_loser_share": "Mega-cap share of loser leg",
        "vol_losers_end": "Loser month-end volume spike", "rate_chg": "Rising 10-year yield"}
dl.index = [lab2[i] for i in dl.index]
simple("tab_delong", dl[["months", "crashes", "AUC signal", "AUC market variance", "difference", "DeLong p"]], {"months": f0, "crashes": f0, "*": f2, "DeLong p": lambda v: "$<0.001$" if v < .001 else f"{v:.3f}"},
       header=["Months", "Crashes", "AUC signal", "AUC market var.", "Difference", "DeLong $p$"], idxname="Signal (same months)")
cc = pd.read_csv(X / "capacity_curve.csv"); cc = cc[cc.days.isin([1, 5])]
cc.index = [f"\\${int(a)}M, {int(d)}-day" for a, d in zip(cc["AUM $M"], cc.days)]
simple("tab_capcurve", cc[["impact bp", "share executable %", "net return %", "approx net Sharpe"]], {"impact bp": f0, "share executable %": f1, "net return %": f2, "approx net Sharpe": f2},
       header=["Impact, bp p.a.", "Executable \\%", "Net return \\%", "Approx. net SR"], idxname="Fund size, horizon")
print("round 3 tables")

# ---- round 4: daily leg rebalancing omitted from the ledger
lr = pd.read_csv(X / "daily_leg_rebalancing.csv", index_col=0)
order = ["Dynamic half WML + half HML Devil", "DM2016, monthly rebalancing", "DM2016", "WML + panic overlay", "WML 3-factor hedged", "WML constant 1x"]
L_ = [r"\begin{footnotesize}", r"\begin{tabular}{lrrccc}", r"\toprule",
      r" & \textbf{Ledger} & \textbf{Omitted} & \multicolumn{3}{c}{\textbf{Net Sharpe: as reported $\rightarrow$ with leg rebalancing}} \\",
      r"\cmidrule(lr){4-6}",
      r"\textbf{Strategy} & \textbf{turnover} & \textbf{turnover} & \textbf{10 bp} & \textbf{75/30/10 bp} & \textbf{150/60/20 bp} \\", r"\midrule"]
for k in order:
    r = lr.loc[k]
    cell = lambda lab: f"{f2(r[f'SR {lab}'])} $\\rightarrow$ {f2(r[f'SR {lab} +hi'])} to {f2(r[f'SR {lab} +lo'])}"
    L_.append(f"{nm(k)} & {r['Ledger turnover x/yr']:.1f}x & {r['Extra x/yr (neutrality)']:.1f}--{r['Extra x/yr (full)']:.1f}x & {cell('10 bp')} & {cell('75/30/10 bp')} & {cell('150/60/20 bp')} \\\\")
L_ += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_legreb.tex").write_text("\n".join(L_) + "\n")
print("round 4 tables")

# ---- round 5: period intervals, French benchmark, 1x cap, code map ----
EX = Path(__file__).resolve().parent / "extra"
bp_ = pd.read_csv(EX / "bootstrap_by_period.csv", index_col=[0, 1])
lab_p = {"1935-2023": "1935--2023 (selection)", "2006-2026": "Mar 2006--Mar 2026", "2016-2026": "2016--Mar 2026", "2024-2026": "2024--Mar 2026 (extension)"}
L_ = [r"\begin{footnotesize}", r"\begin{tabular}{lrrrrr}", r"\toprule",
      r" & \textbf{Days} & \textbf{Managed} & \textbf{Static} & \textbf{Difference} & \textbf{95\% interval} \\", r"\midrule"]
for p_, lab in lab_p.items():
    r = bp_.loc[(p_, "Managed WML - static WML")]
    L_.append(f"{lab} & {int(r.days):,} & {fmt(r.sr_a, '{:.2f}')} & {fmt(r.sr_b, '{:.2f}')} & {fmt(r.point, '{:+.2f}')} & {fmt(r.lo95, '{:.2f}')} to {fmt(r.hi95, '{:.2f}')} \\\\")
L_ += [r"\bottomrule", r"\end{tabular}", r"\end{footnotesize}"]; (OUT / "tab_bootperiod.tex").write_text("\n".join(L_) + "\n")

fb = pd.read_csv(EX / "french_benchmark.csv", index_col=0).loc[["1935-2023", "2005-2023", "2024-2026"]]
fb.index = ["1935--2023, author", "2005--2023, author", "2024--26, ours"]
fb = fb[["months", "corr", "mean_ours_pct", "mean_french_pct", "sharpe_ours", "sharpe_french", "worst_ours_pct", "worst_french_pct"]]
fb.columns = ["N", "Corr.", "Mean", "Mean FF", "SR", "SR FF", "Worst", "Worst FF"]
table("tab_french", fb, {"N": "{:.0f}", "Corr.": "{:.2f}", "*": "{:.2f}", "Worst": "{:.1f}", "Worst FF": "{:.1f}"})

lv = pd.read_csv(EX / "leverage_cap.csv", index_col=0)
lv.index = [lab_p[i] for i in lv.index]
lv = lv[["uncapped", "capped_1x", "static", "vol_uncapped_pct", "vol_capped_pct", "days_above_1x_pct"]]
lv.columns = ["Managed", "Capped at 1x", "Static", "Vol. %", "Vol. capped %", "Days above 1x %"]
table("tab_levcap", lv, {"*": "{:.2f}", "Vol. %": "{:.1f}", "Vol. capped %": "{:.1f}", "Days above 1x %": "{:.0f}"})
print("round 5 tables")
