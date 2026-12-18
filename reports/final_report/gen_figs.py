import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
HERE = Path(__file__).resolve().parent
P = HERE.parents[1]; D = P / "app/data"; OUT = HERE / "figs"; X = HERE / "extra"
import os
if os.environ.get("P053_APP_DATA"): D = Path(os.environ["P053_APP_DATA"])
if not (D / "tables.json").is_file():
    raise SystemExit(f"Result bundle not found: {D / 'tables.json'}. Run app/build_dashboard_data.py after run_all.py "
                     "(authorized data), or set P053_APP_DATA to a folder that holds it.")
sys.path.insert(0, str(P / "src"))
from p053.final_comparison import VALUE_MOMENTUM as SEL, MONTHLY_DM as DM, BENCHMARK as BASE
NAVY, MAROON, BLUE, SKY, GREY, RED, LIGHT = "#142C48", "#9B1C1C", "#285781", "#7FB2E5", "#9AA5B1", "#D64545", "#B8C6D4"
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 9, "axes.titlesize": 9.5,
                     "axes.labelsize": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#E6EBF0",
                     "grid.linewidth": .6, "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "savefig.bbox": "tight", "savefig.pad_inches": .04})
p = pd.read_parquet(D / "ledger.parquet"); p["date"] = pd.to_datetime(p.date)
t = json.loads((D / "tables.json").read_text())
def T(k):
    d = t[k]; return pd.DataFrame(d["data"], index=d["index"], columns=d["columns"])
led = lambda n: p[p.strategy == n].set_index("date")
ser = lambda n, c="net": led(n)[c]
NAME = {"WML constant 1x": "Static WML", "WML vol-matched": "Vol-matched WML", "WML 3-factor hedged": "WML, 3-factor hedged",
        "BS2015": "BS2015 vol scaling", "cdVol": "Downside-vol scaling", "DM2016": "Daily DM2016", DM: "Managed WML (monthly DM2016)",
        "DM2016 hedge + timing": "DM2016 on hedged WML", "skt: k+risk": "Skew-t: k + risk", "skt: mu+risk": r"Skew-t: $\mu$ + risk",
        "skt: risk x Ib": r"Skew-t: risk $\times$ bear", "WML + panic overlay": "WML + panic overlay", "WIN 3f-hedged, static": "Winners only, hedged",
        "WIN 3f-hedged, BS2015": "Winners only, hedged, BS2015", SEL: "Momentum + value (selected)"}
COL = {SEL: MAROON, DM: BLUE, BASE: GREY}
def dd(r):
    w = (1 + r.fillna(0)).cumprod(); return w / w.cummax().clip(lower=1) - 1
def scale10(r): return r * (.10 / (r.loc["1935":"2023"].std() * np.sqrt(252)))
def save(f, name): f.savefig(OUT / name); plt.close(f)

# 1 rebound (actual positions)
w = pd.concat({n: ser(n) for n in [BASE, DM, SEL]}, axis=1).loc["2008-09":"2009-12"].dropna(); v = (1 + w).cumprod() * 100
f, ax = plt.subplots(figsize=(6.4, 2.7))
ax.axvspan(pd.Timestamp("2009-03-09"), pd.Timestamp("2009-09-30"), color=MAROON, alpha=.07, lw=0)
for n in [BASE, DM, SEL]: ax.plot(v.index, v[n], color=COL[n], lw=2 if n == SEL else 1.4, label=f"{NAME[n]} (end: \\${v[n].iloc[-1]:.0f})".replace("\\$", "$"))
ax.text(pd.Timestamp("2009-03-14"), ax.get_ylim()[1] * .96, "Mar 9 – Sep 30, 2009 rebound", color=MAROON, fontsize=8, va="top")
ax.set_ylabel("Value of $100, net of costs"); ax.legend(loc="lower left")
ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10])); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
save(f, "fig01_rebound.pdf")

# 2 exposure only
f, ax = plt.subplots(figsize=(6.4, 2.3))
e1 = ser(DM, "w").loc["2000":].resample("ME").last(); q = ser(SEL, "w").loc["2000":].resample("ME").last()
ax.plot(e1, color=BLUE, lw=1.2, label="Managed WML: WML exposure")
ax.fill_between(q.index, q, 0, color=MAROON, alpha=.13, lw=0); ax.plot(q, color=MAROON, lw=1.2, label="Momentum + value: scale q")
ax.axhline(1, color=GREY, ls=":", lw=1); ax.set_ylabel("Exposure (x)"); ax.set_ylim(-.7, 3.4); ax.legend(loc="upper right", ncol=2)
pk = e1.idxmax(); ax.annotate(f"{e1.max():.1f}x, {pk:%b %Y}", (pk, e1.max()), xytext=(30, -14), textcoords="offset points", fontsize=7.5, color=BLUE,
                              arrowprops=dict(arrowstyle="-", color=BLUE, lw=.6))
save(f, "fig02_exposure.pdf")

# 3 dumbbell with readable labels
h = T("I_summary.xlsx:headline_1935-2023").sort_values("Sharpe net")
f, ax = plt.subplots(figsize=(6.4, 4.3))
for i, s in enumerate(h.index): ax.plot([h.loc[s, "Sharpe net"], h.loc[s, "Sharpe gross"]], [i, i], color="#CBD5DF", lw=2.5, zorder=1)
ax.scatter(h["Sharpe gross"], range(len(h)), s=28, facecolor="white", edgecolor=GREY, zorder=2, label="Gross")
ax.scatter(h["Sharpe net"], range(len(h)), s=[60 if s in (SEL, DM) else 28 for s in h.index], color=[MAROON if s == SEL else BLUE if s == DM else NAVY for s in h.index], zorder=3, label="Net of costs")
ax.set_yticks(range(len(h))); ax.set_yticklabels([NAME[s] for s in h.index]); ax.grid(axis="y", visible=False)
for lab in ax.get_yticklabels():
    if lab.get_text() in (NAME[SEL], NAME[DM]): lab.set_fontweight("bold")
ax.set_xlabel("Annualized Sharpe ratio, 1935–2023"); ax.legend(loc="lower right")
save(f, "fig03_dumbbell.pdf")

# 4 tail months: actual vs at 10% volatility
raw = pd.read_csv(X / "controls_raw.csv", index_col=0); rm = pd.read_csv(X / "controls_risk_matched.csv", index_col=0)
keys = [("Static WML", "Static WML", GREY), ("Managed WML (monthly DM2016)", "Managed WML", BLUE), ("Daily DM2016", "Daily DM2016", NAVY),
        ("Alarm-scaled half WML (no value)", "Half WML, M3-gated", SKY), ("Momentum + value (selected; M3-gated 50/50)", "Momentum + value (selected)", MAROON)]
f, (a1, a2) = plt.subplots(1, 2, figsize=(6.8, 2.5), sharey=True)
for ax, df, title in [(a1, raw, "Actual positions"), (a2, rm, "Scaled to 10% volatility")]:
    vals = [df.loc[k, "Months < -10%"] for k, _, _ in keys]
    ax.barh(range(len(keys)), vals, color=[c for _, _, c in keys], height=.55)
    for i, x in enumerate(vals): ax.text(x + .8, i, f"{x:.0f}", va="center", fontsize=8)
    ax.set_title(title, loc="left"); ax.set_xlabel("Months with a loss worse than −10%, 1935–2023"); ax.grid(axis="y", visible=False)
a1.set_yticks(range(len(keys))); a1.set_yticklabels([l for _, l, _ in keys]); a1.invert_yaxis()
a2.set_xlim(0, 12)
save(f, "fig04_badmonths.pdf")

# 5 drawdowns at 10% volatility
r = pd.concat({n: ser(n) for n in [BASE, DM, SEL]}, axis=1).loc["1935":].dropna()
u = (r.apply(scale10).apply(dd) * 100).resample("ME").min()
f, ax = plt.subplots(figsize=(6.4, 2.6))
ax.fill_between(u.index, u[BASE], 0, color=RED, alpha=.15, lw=0, label="Static WML")
ax.plot(u[DM], color=BLUE, lw=1, label="Managed WML"); ax.plot(u[SEL], color=MAROON, lw=1.1, label="Momentum + value")
ax.set_ylabel("Drawdown at 10% volatility, %"); ax.set_ylim(-55, 2); ax.legend(loc="lower left", ncol=3)
save(f, "fig05_drawdown.pdf")

# 6 cost scenarios
sens = T("I_summary.xlsx:sensitivity_2006-2026"); sc = [("base", "Base"), ("20 bp", "20 bp trading"), ("borrow x2", "Borrow x2"), ("all adverse", "All adverse")]
f, ax = plt.subplots(figsize=(6.4, 2.6))
for j, n in enumerate([SEL, DM, BASE]):
    xs = np.arange(4) + (j - 1) * .26
    ax.bar(xs, [sens.loc[n, s] for s, _ in sc], width=.25, color=COL[n], label=NAME[n])
    for x, s in zip(xs, sc): ax.text(x, sens.loc[n, s[0]] + .01, f"{sens.loc[n, s[0]]:.2f}", ha="center", fontsize=7)
ax.set_xticks(range(4)); ax.set_xticklabels([b for _, b in sc]); ax.set_ylabel("Net Sharpe, Mar 2006–Mar 2026"); ax.set_ylim(0, .8)
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(.5, 1.14)); ax.grid(axis="x", visible=False)
save(f, "fig06_scenarios.pdf")

# 8 change in timing gain with 95% CI
g = pd.read_csv(D / "J_gain_change.csv"); g = g[g["Later period"] == "2016-2026"].set_index("Strategy").loc[["DM2016", "BS2015", "cdVol"]]
f, ax = plt.subplots(figsize=(4.4, 2.4))
ax.errorbar(range(3), g["Change"], yerr=[g["Change"] - g["CI low"], g["CI high"] - g["Change"]], fmt="o", color=MAROON, ecolor=GREY, capsize=4, ms=6)
for i, s in enumerate(g.index): ax.text(i + .08, g.loc[s, "Change"], f"p = {g.loc[s, 'p-value']:.2f}", fontsize=7.5, va="center")
ax.axhline(0, color=NAVY, lw=.8); ax.set_xticks(range(3)); ax.set_xticklabels(["Daily DM2016", "BS2015", "Downside-vol"]); ax.set_xlim(-.5, 2.7)
ax.set_ylabel("Change in timing gain\n(2016-26 minus 1935–2015)"); ax.grid(axis="x", visible=False)
save(f, "fig08_decay.pdf")

# 9 recent
rr = pd.concat({n: ser(n) for n in [SEL, DM, BASE]}, axis=1).loc["2024":"2026-03"].dropna(); rw = (1 + rr).cumprod()
f, ax = plt.subplots(figsize=(4.4, 2.4))
for n in [SEL, DM, BASE]: ax.plot(rw[n], color=COL[n], lw=1.7 if n == SEL else 1.2, label=NAME[n].replace(" (monthly DM2016)", "").replace(" (selected)", ""))
ax.set_ylabel("Growth of $1, net"); ax.legend(loc="upper left")
ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7])); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
save(f, "fig09_recent.pdf")

# 10 crash mechanism (states Jan 1931 - Mar 2026; betas 1927-2023)
ms = T("E_summary.xlsx:WML by market state"); be = T("E_summary.xlsx:Conditional betas 1927-2023").loc[["WIN", "LOS"]]
f, (a1, a2) = plt.subplots(1, 2, figsize=(6.8, 2.6))
lbl = [f"Bear, high vol\n(panic)\nn={ms.iloc[0, 0]:.0f}", f"Bear, calm\nn={ms.iloc[1, 0]:.0f}", f"Bull, high vol\nn={ms.iloc[2, 0]:.0f}", f"Normal\nn={ms.iloc[3, 0]:.0f}"]
a1.bar(range(4), ms["crash_months_pct"], color=[MAROON, LIGHT, LIGHT, LIGHT], width=.6)
for i, v_ in enumerate(ms["crash_months_pct"]): a1.text(i, v_ + .5, f"{v_:.0f}%", ha="center", fontsize=7.5)
a1.set_xticks(range(4)); a1.set_xticklabels(lbl, fontsize=7); a1.set_ylabel("Months with WML < −10%, %"); a1.set_title("Jan 1931 – Mar 2026", loc="left"); a1.grid(axis="x", visible=False)
x = np.arange(2)
a2.bar(x - .18, be["Bear-market beta, down months"], .34, color=SKY, label="Bear market, market falls")
a2.bar(x + .18, be["Bear-market beta, up months"], .34, color=MAROON, label="Bear market, market rebounds")
a2.set_xticks(x); a2.set_xticklabels(["Past winners (long leg)", "Past losers (short leg)"]); a2.set_ylabel("Market beta"); a2.set_ylim(0, 2.9)
a2.set_title("1927-2023", loc="left"); a2.legend(loc="upper left", fontsize=7); a2.grid(axis="x", visible=False)
f.tight_layout(); save(f, "fig10_mechanism.pdf")

# 11 AUC with same-sample benchmarks and Hanley-McNeil 95% intervals
def hm(A_, n1, n0):
    q1, q2 = A_ / (2 - A_), 2 * A_ ** 2 / (1 + A_)
    return 1.96 * np.sqrt((A_ * (1 - A_) + (n1 - 1) * (q1 - A_ ** 2) + (n0 - 1) * (q2 - A_ ** 2)) / (n1 * n0))
na = pd.read_csv(D / "news_auc.csv").set_index("signal"); n2 = pd.read_csv(D / "ns_auc.csv").set_index("signal")
auc = T("H_summary.xlsx:crash_model_auc_oos")["1950-2023"]; a6 = T("H_summary.xlsx:auc_2006_2026")["AUC"]
def item(lab, A_, n1, n, col): return (lab, A_, hm(A_, n1, n - n1), col)
panels = [("Crash models, out of sample, 1950–2023", [item("Combined model (M3)", auc["M3: combined"], 54, 888, MAROON), item("DM2016 states (M2)", auc["M2: DM2016 states"], 54, 888, NAVY), item("Market variance (same months)", auc["s2 (raw)"], 54, 888, GREY)]),
          ("Crowding, 2006–2026", [item("Turnover crowding", a6["turnover crowding"], 21, 242, MAROON), item("Comomentum", a6["comomentum"], 21, 242, MAROON), item("Momentum vol. (same months)", a6["WML vol"], 21, 242, GREY)]),
          ("News (RavenPack), 2000–2026", [item("Negative-news share", na.loc["mkt_neg_share", "AUC (expected direction)"], na.loc["mkt_neg_share", "crash months"], na.loc["mkt_neg_share", "months"], NAVY),
                                            item("Market variance (same months)", na.loc["mkt_neg_share", "AUC of market variance, same months"], na.loc["mkt_neg_share", "crash months"], na.loc["mkt_neg_share", "months"], GREY),
                                            item("Loser-leg sentiment shock", na.loc["los_sent_chg", "AUC (expected direction)"], na.loc["los_sent_chg", "crash months"], na.loc["los_sent_chg", "months"], MAROON),
                                            item("Market variance (same months)", na.loc["los_sent_chg", "AUC of market variance, same months"], na.loc["los_sent_chg", "crash months"], na.loc["los_sent_chg", "months"], GREY)]),
          ("Macro and large caps", [item("VIX level", n2.loc["vix", "AUC (expected direction)"], n2.loc["vix", "crash months"], n2.loc["vix", "months"], NAVY),
                                    item("Market variance (same months)", n2.loc["vix", "AUC of market variance, same months"], n2.loc["vix", "crash months"], n2.loc["vix", "months"], GREY),
                                    item("Mega-cap share of losers", n2.loc["lc_loser_share", "AUC (expected direction)"], n2.loc["lc_loser_share", "crash months"], n2.loc["lc_loser_share", "months"], MAROON),
                                    item("Market variance (same months)", n2.loc["lc_loser_share", "AUC of market variance, same months"], n2.loc["lc_loser_share", "crash months"], n2.loc["lc_loser_share", "months"], GREY)])]
f, axs = plt.subplots(2, 2, figsize=(6.9, 4.4))
for ax, (title, items) in zip(axs.ravel(), panels):
    ax.barh(range(len(items)), [i[1] for i in items], xerr=[i[2] for i in items], color=[i[3] for i in items], height=.55, error_kw=dict(ecolor="#555", lw=.8, capsize=2))
    for k_, i in enumerate(items): ax.text(min(i[1] + i[2], .97) + .01, k_, f"{i[1]:.2f}", va="center", fontsize=7)
    ax.set_yticks(range(len(items))); ax.set_yticklabels([i[0] for i in items], fontsize=7); ax.invert_yaxis()
    ax.axvline(.5, color=GREY, ls=":", lw=1); ax.set_xlim(.2, 1.05); ax.set_title(title, loc="left"); ax.grid(axis="y", visible=False)
for ax in axs[1]: ax.set_xlabel("Crash-month AUC with 95% interval")
f.tight_layout(); save(f, "fig11_auc.pdf")

# 12 skew-t
h_ = T("I_summary.xlsx:headline_1935-2023").loc[["skt: mu+risk", "skt: k+risk", DM]]
oos = pd.read_csv(D / "D_oos_performance.csv", index_col=0)
order = [("risk (baseline)", "Original risk signal"), ("risk (baseline) | signed", "Original, no shorting in bull markets"), ("rho only", "Skewness component only"),
         ("risk z-score", "Standardized risk signal"), ("risk z-score | signed", "Standardized, no shorting in bull (repair)"), ("DM2016 (benchmark)", "Daily DM2016 (benchmark)")]
f, (a1, a2) = plt.subplots(1, 2, figsize=(6.9, 2.7), gridspec_kw={"width_ratios": [1, 1.5]})
x = np.arange(3)
a1.bar(x - .18, h_["Sharpe gross"], .34, color=LIGHT, label="Gross"); a1.bar(x + .18, h_["Sharpe net"], .34, color=[NAVY, NAVY, BLUE], label="Net")
a1.set_xticks(x); a1.set_xticklabels(["Skew-t\n$\\mu$ + risk", "Skew-t\nk + risk", "Managed\nWML"], fontsize=7.5); a1.set_ylabel("Sharpe, 1935–2023"); a1.legend(); a1.grid(axis="x", visible=False)
o = oos.loc[[k for k, _ in order], "Sharpe"]
a2.barh(range(len(o)), o.values, color=[RED if v_ < 0 else (MAROON if i == "risk z-score | signed" else NAVY if "DM2016" in i else LIGHT) for i, v_ in o.items()], height=.55)
for k_, v_ in enumerate(o.values): a2.text(v_ + (.04 if v_ >= 0 else -.04), k_, f"{v_:+.2f}", va="center", ha="left" if v_ >= 0 else "right", fontsize=7)
a2.set_yticks(range(len(o))); a2.set_yticklabels([l for _, l in order], fontsize=7); a2.invert_yaxis(); a2.axvline(0, color=GREY, lw=.8)
a2.set_xlim(-2.4, 1.3); a2.set_xlabel("Gross Sharpe, Jan 2024–Mar 2026"); a2.grid(axis="y", visible=False)
f.tight_layout(); save(f, "fig12_skewt.pdf")

# 14 execution with return reference
k = pd.read_csv(D / "K_execution_cost_sensitivity.csv")
k = k[(k.period == "2006-2026") & (k.aum_M == 100) & (k.participation_limit.round(3) == .1) & (k.impact_coefficient == .5)].sort_values("execution_days")
cap = T("I_summary.xlsx:capacity_candidates").loc[[BASE, DM]]; hl = T("I_summary.xlsx:headline_2006-2026").loc[DM]
gross_bp = (hl["Net return % / yr"] + hl["Cost drag % / yr"]) * 100
f, (a1, a2) = plt.subplots(1, 2, figsize=(6.9, 2.5), gridspec_kw={"width_ratios": [1.1, 1]})
lo, hi = cap["capacity low ($M, 1-day trading)"].astype(float), cap["capacity high ($M, 5-day trading)"].astype(float)
a1.barh([0, 1], hi - lo, left=lo, color=[GREY, BLUE], height=.45)
for i in range(2): a1.text(hi.iloc[i] + 4, i, f"${lo.iloc[i]:.0f}M–${hi.iloc[i]:.0f}M", va="center", fontsize=7.5)
a1.set_yticks([0, 1]); a1.set_yticklabels(["Static WML", "Managed WML"]); a1.set_xlim(0, 285); a1.set_xlabel("Fund size, $ million (1- to 5-day execution)"); a1.grid(axis="y", visible=False)
x = np.arange(len(k))
a2.bar(x, k.annual_linear_cost_bps_AUM_priced, .5, color=BLUE, label="Linear (10 bp)")
a2.bar(x, k.annual_temporary_impact_bps_AUM_priced, .5, bottom=k.annual_linear_cost_bps_AUM_priced, color=MAROON, label="Temporary impact")
for i, r_ in enumerate(k.itertuples()): a2.text(i, r_.annual_total_cost_bps_AUM_priced + 12, f"{r_.annual_total_cost_bps_AUM_priced:.0f}", ha="center", fontsize=7.5)
a2.axhline(gross_bp, color=NAVY, ls="--", lw=1); a2.text(2.45, gross_bp + 15, f"Gross return, managed WML: {gross_bp:.0f} bp", ha="right", fontsize=7, color=NAVY)
a2.set_ylim(0, gross_bp * 1.15); a2.set_xticks(x); a2.set_xticklabels([f"{int(d_)}-day" for d_ in k.execution_days]); a2.set_ylabel("bp of AUM per year, $100M fund")
a2.legend(fontsize=7, loc="center right"); a2.grid(axis="x", visible=False)
f.tight_layout(); save(f, "fig14_execution.pdf")

# 15 signal decay
sd = T("D_summary.xlsx:Signal decay 1935-2023"); xs = [int(c.split()[1].rstrip("d")) for c in sd.columns]
f, ax = plt.subplots(figsize=(4.6, 2.5))
for s, c, lab in [("DM2016", NAVY, "Daily DM2016"), ("skt_mu_risk", MAROON, r"Skew-t: $\mu$ + risk"), ("skt_k_risk", RED, "Skew-t: k + risk"), ("BS2015", SKY, "BS2015 vol scaling"), ("WML", GREY, "Vol-matched WML")]:
    ax.plot(xs, sd.loc[s], marker="o", ms=3, color=c, lw=1.5, label=lab)
ax.set_xlabel("Execution delay, trading days"); ax.set_ylabel("Sharpe, 1935–2023, gross"); ax.legend(fontsize=7, ncol=2)
save(f, "fig15_signal_decay.pdf")

# 16 wealth at 10% volatility
cw = (1 + r.apply(scale10)).cumprod()
f, ax = plt.subplots(figsize=(6.4, 2.6))
for n in [BASE, DM, SEL]: ax.plot(cw[n], color=COL[n], lw=1.4 if n != BASE else 1.1, label=NAME[n])
ax.set_yscale("log"); ax.set_ylabel("Growth of $1 at 10% volatility (log)"); ax.legend(loc="upper left")
ax.axvline(pd.Timestamp("2024-01-01"), color=GREY, ls=":", lw=1)
save(f, "fig16_wealth.pdf")

# 17 value-cost boundary
gr = pd.read_csv(X / "value_cost_grid.csv", index_col=0); raw_ = pd.read_csv(X / "controls_raw.csv", index_col=0)
f, ax = plt.subplots(figsize=(4.8, 2.6))
for (vto, d_), c in zip(gr.groupby("value turnover / month"), [MAROON, RED, SKY, GREY]):
    ax.plot(d_["value borrow %"], d_["Sharpe 1935-2023"], marker="o", ms=3, color=c, lw=1.4, label=f"Value turnover {vto:.2f}/month")
ax.axhline(raw_.loc["Alarm-scaled half WML (no value)", "Sharpe"], color=NAVY, ls="--", lw=1)
ax.text(8, raw_.loc["Alarm-scaled half WML (no value)", "Sharpe"] + .01, "Half WML, M3-gated (no value)", ha="right", fontsize=7, color=NAVY)
ax.set_xlabel("Value short-leg borrow fee, % a year"); ax.set_ylabel("Net Sharpe, 1935–2023"); ax.legend(fontsize=7, loc="lower left")
save(f, "fig17_valuecost.pdf")

# 18 mechanism: value in momentum-crash states
mc = pd.read_csv(X / "mechanism_states.csv", index_col=0).loc[["Bull markets", "Bear markets, market down", "Bear-market rebounds (market up)"]]
f, ax = plt.subplots(figsize=(4.8, 2.4)); x = np.arange(3)
ax.bar(x - .18, mc["Mean WML %"], .34, color=GREY, label="WML"); ax.bar(x + .18, mc["Mean HML Devil %"], .34, color=MAROON, label="HML Devil (value)")
for i, (a_, b_) in enumerate(zip(mc["Mean WML %"], mc["Mean HML Devil %"])):
    ax.text(i - .18, a_ + (.2 if a_ >= 0 else -.6), f"{a_:.1f}", ha="center", fontsize=7); ax.text(i + .18, b_ + (.2 if b_ >= 0 else -.6), f"{b_:.1f}", ha="center", fontsize=7)
ax.axhline(0, color=NAVY, lw=.8); ax.set_xticks(x); ax.set_xticklabels([f"Bull markets\nn={mc.iloc[0,0]:.0f}", f"Bear, market down\nn={mc.iloc[1,0]:.0f}", f"Bear, market up\nn={mc.iloc[2,0]:.0f}"])
ax.set_ylabel("Mean monthly return, %"); ax.legend(fontsize=7, loc="upper left"); ax.grid(axis="x", visible=False)
save(f, "fig18_valuemech.pdf")
print(sorted(x_.name for x_ in OUT.iterdir()))
