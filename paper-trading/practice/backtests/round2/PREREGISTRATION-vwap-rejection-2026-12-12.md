# Pre-registration: day-trade VWAP-rejection shorts (paper only, informational, not advice)
Written 2026-12-12 10:04 EST (ET), **before any variant was run on either window** (a 12-session dev smoke test, Mar 2025, only checked that the code runs; its output was not read for results).

## Question (Director / Stock Trader weekly review)
Live week of Dec 7-11, 2026: VWAP-rejection shorts went 0 for 5 (-6.13R) while ORB shorts made +1.88R. Test two options against the current rules (v1.1 baseline):
- (a) drop VWAP-rejection shorts entirely;
- (b) keep them only when SPY has been below its own session VWAP for at least 30 consecutive minutes at entry, with +/-1-step neighbors 20 and 40 minutes.

## Prior knowledge disclosed up front
Study 1 (PR #194/#201 line, Dec 9) already ran the **baseline (V0)** and **"no VWAP-rejection short" (its V3)** on the same code and the same Jul 2025-Nov 2026 test window: test 640 trades +0.039R / 536 trades +0.032R, dev 433 / 382 trades; by setup VWAP rejection short test n=120 -0.019R, dev n=59 -0.397R. So the test window is **not fresh for variants V0 and V1**; this study re-runs them on the same bars and should reproduce those numbers (a reproduction check, reported). Only the SPY-persistence variants (V2-V4) are new on the test window. No threshold was chosen from those numbers: 30 minutes is the Director's, 20 and 40 are the +/-1-step neighbors.

## Rules and harness (reused, not rewritten)
- Engine rules v1.1 as ported in `study1-sip/sim.py` (entry/exit loop, limits, SPY gates, fill model, constants from the engine's `dtlib.py`). The only code change is an optional gate, `var['spy_below_min']`, applied to VWAP-rejection shorts after all existing short gates.
- Gate definition: at the entry minute T, take SPY's last completed 1-minute bar (the one the engine's existing "SPY below VWAP" gate reads) and walk back while each bar's close < SPY's running session VWAP. Entry is allowed only if the unbroken run spans >= N minutes (first bar to last bar, inclusive: last.t - first.t in minutes + 1 >= N). If SPY is not below VWAP on that bar, the run is 0 and the entry is blocked.
- Sizing, 2R target, breakeven at +1R, flatten 3:55 PM, blackouts, FOMC lists, max 3 trades / 2 open, 2% risk on a fixed $1,000 base per day: unchanged.

## Variants (5 of the 6 allowed)
| ID | Rule |
|---|---|
| V0 | baseline v1.1 |
| V1 | (a) drop VWAP-rejection shorts |
| V2 | (b) keep only if SPY below VWAP >= 20 min |
| V3 | (b) keep only if SPY below VWAP >= 30 min (the proposal) |
| V4 | (b) keep only if SPY below VWAP >= 40 min |

## Data (decided after probing Robinhood, before any result)
- **Robinhood probe (read-only `get_equity_historicals`, SPY, interval minute, regular, split)**: real bars exist only from about Oct 28-30, 2026 (Oct 27 and every earlier date, Oct 22, Oct 15, Oct 1, Aug 3, Jun 2026, Jul 2025, Jun 2024, and 5-minute bars Jun 2025, came back as flat `interpolated: true` filler at 705.37 with volume 0). Real data exist on Oct 30, Nov 2 and Nov 16. So Robinhood minute history is about 6 weeks, about 23 test-window sessions, and none of the dev window.
- The connector gateway also truncates each response to 20,000 bytes, about 50 minute bars. A full session for one symbol takes about 8 calls, so even those 23 sessions x about 15 candidates would be about 2,800 calls, far over the 150-call limit. **Robinhood is therefore not used for any result here.**
- **All results use the harness's current source, Alpaca IEX 1-minute regular-session bars** (cached locally as `dt-backtest/data/days/*.pkl`, built by `prep_days_sip.py` logic from IEX 1-minute bars; universe, ADV, gap and Rule 201 from Alpaca SIP daily bars). Primary spec: IEX coverage >= 85%, as in Study 1. Sensitivities, reported and never used to choose: IEX with no coverage filter (cov 0), and Alpaca SIP 1-minute bars (`days_sip`, coverage >= 85%).
- Dec 1-9, 2026 (outside both windows, used earlier only to validate the harness against the live ledger) is run on IEX as a descriptive extra, not part of any verdict. Dec 10-11 are not in the local cache.

## Windows and costs
- Dev: 2024-06-03 to 2025-06-30. Test: 2025-07-01 to 2026-11-30 (untouched by tuning; there is nothing to tune). Dev is run and read first, then test, once per spec.
- Costs 0.05% per side (primary) and 0.10% per side (stress), applied to entries and exits as in `sim.py`.

## Statistics and pass bar (test window, primary spec, full book per variant)
1. n >= 150 trades. 2. Mean R >= +0.20 at 0.05%. 3. Day-clustered bootstrap 95% CI lower bound > 0 (10,000 resamples over all sessions incl. zero-trade days, seed 20261212). 4. Mean R > 0 at 0.10%. 5. Positive in more than half of the calendar quarters. Added round-2 conditions (`passbar2.py`):
6. Walk-forward: for the (b) family, rolling 6-month train / 3-month out-of-sample over Jun 2024-Nov 2026 with grid N in {20, 30, 40}; selection uses only prior data; pooled OOS mean R >= +0.10, CI low > 0, most OOS segments positive. (a) has no tunable parameter, so walk-forward is not defined for it; its consistency is shown by quarters and by four equal sequential folds of the test window.
7. Neighbor stability on the book mean R: center > 0 and each +/-1-step neighbor has >= 50 trades, mean R > 0 and >= 50% of the center's. Center V3 with neighbors V2 and V4. For (a), the ladder 20 -> 30 -> 40 -> drop makes V4 the neighbor of V1.
- A variant "PASSES" only with all seven. Because every variant is the full book and differs from baseline by one setup, a variant that does not pass can still be reported as better or worse than baseline: paired per-session difference in total R (variant - V0) with a day-clustered 95% CI. That is **informational only**; it does not turn a fail into a pass.
- Also reported for every variant: VWAP-rejection trades alone (n, mean R, CI, 0.10% cost), the remaining book (ORB + VWAP reclaim), by setup and side.
- Five variants, two costs, three data specs: the multiple-testing caveat applies, and a single pass at 95% would be weak evidence. Low trade counts are a valid finding.

## Frozen code (sha256)
- `vwap_rej_run.py` e31022ba23e47b657d585ebd0096eefbd3cce6c031fc05743308a5e29c881285
- `vwap_rej_analyze.py` eec81782d321993e0c73297973a132ae324549eb94c2cde3beffdd13434e8f0f
- `study1-sip/sim.py` 6d18d298829cc18770174f2f7bc4b067354d11f31b1b8842412f05b07b2073fd (the SPY-persistence gate is the only change from the Study 1 file)
