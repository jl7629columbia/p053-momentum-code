# Presentation guide

## Choose the right view

- **Sponsor story:** `app/dashboard.py`, the default page of `app/main.py` (port 8503). This follows the six-part presentation structure.
- **Detailed research review:** `app/research_review.py`, the second sidebar page of `app/main.py`. This is organized into seven workstreams with methods, results, issues and discussion questions.

Use the sponsor dashboard's main story for a linear presentation. Expand technical details when asked. Verify that the application's `app/data/` snapshot matches the results being presented.

## Six-part sponsor story

| Part | The question to answer | Evidence to show |
|---|---|---|
| Executive summary and sponsor objective | What is the trading problem and why continue the project? | Plain versus managed momentum, net of stated costs; label the selected episode and sample |
| Inherited work and this semester's work | What was supplied, and what did the team build? | Author package → stock reconstruction → lagged rules → cost ledger → validation |
| Findings and validation | What survives costs and what limits implementation? | The 15-candidate comparison ([SELECTION15.md](SELECTION15.md)), with the original 14-candidate result as reference; drawdown/exposure diagnostics, capacity and fee scenarios |
| Obstacles and lessons | Which ideas failed or remain uncertain? | Fast-signal costs, weak incremental predictors, recent underperformance and observed execution issues |
| Next-semester plan | What will change the sponsor's decision? | Dated forward test, tail-risk controls and portability; concrete deliverables |
| Continuation request | What does the team need? | Borrow availability/cost data, target fund constraints and a regular review cadence |

## Comparison rules for presenters

1. Distinguish **constant WML**, **monthly DM2016** (the previous 14-candidate choice, still the strongest under modern all-adverse costs), the **value/momentum combination** (the current 15-candidate choice via the turnover tie rule; retrospective expansion) and **daily-rule diagnostic** results.
2. Label each sample and cost convention. Selection history is 1935–2023; the already observed recent extension ends in March 2026.
3. A lower-risk portfolio will often have a shallower drawdown. Do not treat lower exposure by itself as evidence of better timing.
4. The original candidate-family significance does not cover every later exploratory experiment.
5. Capacity and impact are scenarios, not proof of executable fund performance. Delayed-trade P&L and borrow availability remain separate issues.
6. Forward paper trading tests operational discipline first. A few months of recorded signals cannot establish long-run profitability.

The earlier numeric speaking notes are retained as [historical presentation notes](history/presentation_notes_2026-11-29.md). They document a prior five-slide plan; use the current six-part guide above for navigation and verify any historical numbers against the current snapshot.
