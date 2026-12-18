# New research after the December 1 MT review

Draft report text. All three studies are exploratory and leave the frozen Notebook I results unchanged.

## 1. News sentiment as a momentum crash signal (scripts/research/news/)

**Question.** Does public news add crash information beyond the market-state variables already used by DM2016?

**Data and construction.** RavenPack Analytics (Dow Jones edition) via WRDS, 2000 – March 2026, following the
DataDrivenMethods/sentlib conventions: relevance ≥ 90, a detected and novel event, technical-analysis stories removed,
and a 15:30 New York cutoff so that news is only used once it could be traded on. Signals are aggregated to the whole
market and to the loser and winner deciles, measured in month t−1 and used for month t. The direction in which each
signal should indicate risk was fixed before results were inspected.

**Results.**
- The best signal, the market's share of negative news events, ranks next-month crashes with AUC 0.65 (2000–2026),
  below market variance (0.75). Loser-leg sentiment signals are uninformative (AUC 0.42–0.52).
- Adding news variables to the walk-forward crash model lowers out-of-sample AUC (0.67 → 0.58 for market news,
  2008–2026; 0.56 → 0.50 for loser-leg news, 2012–2026).
- Halving exposure when negative-news share is high improves untimed WML (Sharpe 0.35 → 0.46, maximum drawdown
  −81% → −61%, before costs) but does not improve DM2016.

**Interpretation.** News carries crash information, but most of it is already captured by market variance and the
bear-market indicator that DM2016 uses. Samples are short (22–33 crash months), so these results are indicative.

## 2. Turnover-penalized rebalancing (scripts/research/turnover_control.py)

**Question.** Can controlling turnover inside portfolio construction, as in the IEOR E4576 Week 12 optimizer, reduce
the trading costs that limit momentum timing?

**Method.** Each month-end the book moves toward the value-weighted decile target (scaled by the DM2016 weight) by
solving min ½‖x − target‖² + penalty·Σ|x − current| subject to dollar neutrality. This is the course optimizer's
objective with an identity covariance; the closed-form solution matches the course OSQP solver to 2.4e-6, and a zero
penalty reproduces our monthly WML exactly. The penalty was chosen on 2006–2015 and evaluated once on 2016 – March 2026.

**Results.** For DM2016, the penalty chosen on 2006–2015 raises design-period net Sharpe slightly (0.80 → 0.84 at
10 bp) but lowers the evaluation-period net Sharpe from 0.82 to 0.63, even though annual turnover falls from 5.0x to
3.6x. For static WML any penalty lowers net Sharpe at 10–30 bp.

**Interpretation.** Momentum signals decay quickly; holding stale positions to save trades costs more return than it
saves at realistic cost levels. Full monthly rebalancing remains preferable.

## 3. Large-cap, trading-volume and macro signals (scripts/research/new_signals/, scripts/research/macro/)

**Question.** The MT suggested three sources of crash information beyond prices: the behavior of large stocks,
abnormal trading volume when investors exit together, and macro or rate events.

**Data and construction.** Large-cap and volume signals use daily CRSP common stocks (2005 – March 2026) and our
decile holdings; macro signals use public FRED series (VIX from 1990, Baa–Treasury credit spread from 1986, Treasury
and federal funds rates from the 1950s–60s). All signals are measured by the end of month t−1, and the direction in
which each should indicate crash risk was fixed before results were inspected. Tests mirror the news study.

**Results.**
- **Large caps.** The share of the loser leg's market cap held by the 100 largest stocks ranks crash months weakly
  (AUC 0.55); last month's rebound of large losers relative to large winners does not (0.48).
- **Volume.** Abnormal dollar volume of losers and of the whole market does not precede crashes in the expected
  direction (AUC 0.37 and 0.40); a month-end volume spike in the loser leg shows some information (0.62).
- **Macro.** VIX (0.75) and credit spreads (0.72) rank crashes about as well as realized market variance (0.75), which
  they largely duplicate. Rising 10-year yields and federal funds rates do not precede crashes (0.43 and 0.40).
- **Models.** Adding any group to the DM2016 state model lowers out-of-sample AUC (macro 0.73 → 0.63 from 2000;
  large caps 0.58 → 0.56 and volume 0.58 → 0.53 from 2012).
- **Position rules.** Halving untimed WML when VIX or credit spreads are high improves it markedly (Sharpe 0.53 → 0.67
  and 0.61 → 0.76; maximum drawdown −81% → −50% and −52%), but DM2016 is essentially unchanged. One rule improves
  DM2016: halving exposure when mega caps are a large share of the loser leg (Sharpe 0.53 → 0.61, worst month −15% →
  −7%, 2006–2026, before costs).

**Interpretation.** Macro stress measures repeat what DM2016 already uses. The large-cap result is consistent with
the MT's intuition that crashes are driven by large stocks, but with 22 signal–strategy combinations tested and only
22 crash months, it is a hypothesis to test on a longer CRSP history next semester, not a finding.
