# Notebook K: execution schedules and optimal-execution theory

Draft report section. Theory follows the IEOR E4576 Week 12 summary "Optimal Execution: Almgren–Chriss vs Obizhaeva–Wang".
Numbers are from Notebook K (2006 – March 2026, USD 100M AUM, 10% ADV participation cap, impact coefficient η = 0.5).

## What Notebook K assumes

Each month-end order is executed from the next trading session, in equal slices over D = 1, 3 or 5 days. The modeled
cost of trading q dollars of a stock is

C(q, D) = q · 10 bp + q · η · σ · √(q / (D · ADV)),

a flat charge plus a square-root temporary impact that applies to each day's slice and does not carry over to later days.

| Schedule | Flat cost (bp/yr) | Temporary impact (bp/yr) | Total (bp/yr) | Orders completed within cap |
|---|---:|---:|---:|---:|
| 1 day | 91.8 | 206.7 | 298.5 | 89.5% |
| 3 days | 91.8 | 119.3 | 211.1 | 96.9% |
| 5 days | 91.8 | 92.4 | 184.2 | 98.1% |

## Why equal slices: Almgren–Chriss

Almgren–Chriss models a trader who must complete an order X₀ over [0, T] with temporary impact paid only on shares
traded at time t, and minimizes expected cost plus λ times its variance. The optimal remaining inventory is

X_t = X₀ · sinh(κ(T − t)) / sinh(κT),  κ = S₀σ √(λ/η).

- **Risk-neutral trader (κ → 0):** the solution is a straight line, X_t = X₀(1 − t/T), i.e. equal slices (TWAP).
  Because the cost per unit of time is convex in the trading rate, spreading the order evenly minimizes total impact.
  This holds for the square-root impact used in K as well as for linear impact. **K's equal-slice schedules are
  therefore the risk-neutral optimum.**
- **Risk-averse trader (κ > 0):** the schedule is front-loaded, trading faster at the start to reduce exposure to
  price moves while the order is open. K does not model this timing risk.

## Why longer schedules are cheaper, and by how much

With square-root impact and equal slices, total temporary impact scales as 1/√D. K's estimates follow this almost
exactly: 206.7/119.3 = 1.73 ≈ √3 and 206.7/92.4 = 2.24 ≈ √5. The savings are a direct consequence of the impact model,
not an empirical finding. The flat 10 bp charge does not change with slicing, which K confirms (91.8 bp/yr in every
schedule), and the zero-impact control shows no spurious savings.

## When the order book refills slowly: Obizhaeva–Wang

Obizhaeva–Wang replaces instantaneous impact with a transient impact that decays at rate β as the order book
refills (book depth 1/λ). The risk-neutral optimum trades equal blocks at the start and end,
q₀ = q_T = X₀ / (βT + 2), and a constant rate in between; as βT → ∞ it returns to TWAP. With risk aversion the first
block grows and the interior is front-loaded.

For K this means:
- K assumes each day's impact has fully decayed by the next day (βT large across days), so equal daily slices are
  consistent with Obizhaeva–Wang as well.
- If impact persists across days in the small-cap loser leg (slow resilience), part of the modeled saving from
  5-day slicing would disappear, and the optimal schedule would include larger first and last blocks.

## Limitations and next steps

1. **Uncalibrated impact.** η is a scenario parameter; σ and ADV are estimated from the prior month. Calibrating η and
   the resilience β from trade-level data (TAQ) or closing-auction data (as in the Week 12 NYSE imbalance example) is
   the first next-semester task.
2. **Timing risk.** Slower execution leaves the order exposed to price moves. Almgren–Chriss variance is
   σ²S₀² ∫X_t² dt, which for TWAP over D days grows roughly linearly in D. A risk-adjusted horizon choice needs this term.
3. **Alpha decay.** Momentum and DM2016 positions are stale while unexecuted. The December follow-up showed that one
   extra day of delay barely changes the selected monthly rule (net Sharpe 1.088 → 1.085, 1935–2023), so multi-day
   slicing is unlikely to cost much signal value for this strategy.
