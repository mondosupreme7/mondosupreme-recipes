"""VWAP-rejection short study: run pre-registered variants over a window; writes one trades CSV per (source, cov, window).
Reuses study1-sip/sim.py (a port of the live engine's entry/exit loop; rules constants from the engine's dtlib.py). No strategy
logic is rewritten here; the only sim.py change is the optional var['spy_below_min'] gate. Paper only, not advice.
Usage: vwap_rej_run.py <iex|sip> <min_cov> <dev|test|dec>   (bars come from the local Alpaca day-pickles; see PREREGISTRATION)"""
import sys, os, glob, pickle
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'study1-sip'))
import pandas as pd
import sim
from datetime import date
from concurrent.futures import ProcessPoolExecutor
VARIANTS = {
    'V0_baseline': {},
    'V1_drop_vwap_rejection_short': {'no_vwap_reject': True},
    'V2_vwap_rej_if_SPY_below_vwap_20m': {'spy_below_min': 20},
    'V3_vwap_rej_if_SPY_below_vwap_30m': {'spy_below_min': 30},
    'V4_vwap_rej_if_SPY_below_vwap_40m': {'spy_below_min': 40},
}
WINDOWS = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30)),
           'dec': (date(2026, 12, 1), date(2026, 12, 9))}   # 'dec' = descriptive only, outside both windows
COSTS = [0.0005, 0.0010]
DATA = {'iex': '/workspace/dt-backtest/data/days', 'sip': '/workspace/dt-backtest/data/days_sip'}
OUT = os.environ.get('VR_OUT', '/workspace/vwap-rej-work/results')

def one(args):
    f, min_cov = args
    day = pickle.load(open(f, 'rb')); out = []
    for vn, var in VARIANTS.items():
        for c in COSTS:
            tr, _ = sim.run_day(day, var, c, min_cov=min_cov)
            for t in tr:
                out.append(dict(variant=vn, cost=c, date=str(t['date']), symbol=t['symbol'], side=t['side'], setup=t['setup'],
                                entryEt=t['entryDt'].strftime('%H:%M'), exitEt=t['exitDt'].strftime('%H:%M'), exitReason=t['exitReason'],
                                stopPct=round(100 * t['stopPct'], 3), r=round(t['r'], 4), pnl=round(t['pnl'], 2),
                                spyVsVwap=round(t['spyVsVwap'], 4)))
    return str(day['date']), out

if __name__ == '__main__':
    src, min_cov, win = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    a, b = WINDOWS[win]
    files = sorted(f for f in glob.glob(DATA[src] + '/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)
    rows, sessions = [], []
    with ProcessPoolExecutor(6) as ex:
        for d, o in ex.map(one, [(f, min_cov) for f in files], chunksize=4):
            sessions.append(d); rows += o
    pd.DataFrame(rows).to_csv(f'{OUT}/trades_{src}_cov{int(min_cov*100)}_{win}.csv', index=False)
    pd.Series(sessions).to_csv(f'{OUT}/sessions_{src}_cov{int(min_cov*100)}_{win}.csv', index=False, header=['date'])
    print(src, min_cov, win, 'sessions', len(sessions), 'trades', len(rows) // (len(VARIANTS) * len(COSTS)) if rows else 0, '(V0 avg)')
