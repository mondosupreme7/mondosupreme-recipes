"""Analyze the VWAP-rejection study trades (pre-registered in PREREGISTRATION-vwap-rejection-2026-12-12.md).
Usage: vwap_rej_analyze.py <iex|sip> <min_cov> [out.json]. Reads trades_<src>_cov<cov>_{dev,test,dec}.csv from $VR_OUT. Paper only, not advice."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import passbar2
OUT = os.environ.get('VR_OUT', '/workspace/vwap-rej-work/results')
SEED = 20261212; REPS = 10000
VR = 'VWAP rejection'
NGRID = {'V2_vwap_rej_if_SPY_below_vwap_20m': 20, 'V3_vwap_rej_if_SPY_below_vwap_30m': 30, 'V4_vwap_rej_if_SPY_below_vwap_40m': 40}

def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'

def boot_mean(t, sessions, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(sessions, fill_value=0)
    s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s)))
    S, N = s[idx].sum(1), n[idx].sum(1); m = S[N > 0] / N[N > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]

def stats(t, sessions, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), win=round(100 * float((t.r > 0.05).mean()), 1), expR=round(float(t.r.mean()), 3),
                sumR=round(float(t.r.sum()), 2), ci95=boot_mean(t, sessions, rng))

def delta(t, base, sessions, rng):
    a = t.groupby('date')['r'].sum().reindex(sessions, fill_value=0).values
    b = base.groupby('date')['r'].sum().reindex(sessions, fill_value=0).values
    d = a - b; idx = rng.integers(0, len(d), size=(REPS, len(d))); m = d[idx].mean(1) * len(d)
    return dict(dSumR=round(float(d.sum()), 2), ci95=[round(float(np.percentile(m, 2.5)), 2), round(float(np.percentile(m, 97.5)), 2)])

def window(src, cov, win):
    f = f'{OUT}/trades_{src}_cov{cov}_{win}.csv'
    T = pd.read_csv(f); S = sorted(pd.read_csv(f'{OUT}/sessions_{src}_cov{cov}_{win}.csv').date)
    return T, S

def analyze_window(T, S, rng):
    res = {'sessions': len(S), 'variants': {}}
    folds = np.array_split(np.array(S), 4)
    base5 = T[(T.variant == 'V0_baseline') & (T.cost == 0.0005)]
    for vn in sorted(T.variant.unique()):
        t5 = T[(T.variant == vn) & (T.cost == 0.0005)]; t10 = T[(T.variant == vn) & (T.cost == 0.001)]
        rec = dict(book5=stats(t5, S, rng), book10=stats(t10, S, rng),
                   vwapRej5=stats(t5[t5.setup == VR], S, rng), vwapRej10=stats(t10[t10.setup == VR], S, rng),
                   rest5=stats(t5[t5.setup != VR], S, rng))
        if vn != 'V0_baseline': rec['deltaVsBaseline5'] = delta(t5, base5, S, rng)
        if len(t5):
            qq = t5.assign(q=t5.date.map(q)); allq = sorted({q(s) for s in S})
            rec['byQuarter'] = {k: dict(n=int(len(g)), expR=round(float(g.r.mean()), 3)) for k, g in qq.groupby('q')}
            pos = sum(1 for k in allq if rec['byQuarter'].get(k, {}).get('expR', 0) > 0)
            rec['quartersPositive'] = f'{pos}/{len(allq)}'
            rec['byFold'] = [dict(n=int(len(g)), expR=round(float(g.r.mean()), 3) if len(g) else None)
                             for g in (t5[t5.date.isin(set(fd))] for fd in folds)]
            rec['bySetupSide'] = {f'{k[0]} {k[1]}': dict(n=int(len(g)), expR=round(float(g.r.mean()), 3)) for k, g in t5.groupby(['setup', 'side'])}
            b5 = rec['book5']
            checks = {'n>=150': b5['n'] >= 150, 'expR>=+0.20 @0.05%': b5['expR'] >= 0.2, 'CI low>0 @0.05%': b5['ci95'][0] > 0,
                      'expR>0 @0.10%': (rec['book10'].get('expR') or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
            rec['mainBar'] = dict(checks=checks, PASS=all(checks.values()))
        res['variants'][vn] = rec
    return res

def neighbor(vals, center, label):
    """vals: {name: (n, expR)} book-level at 0.05%; ladder order given by label list. Rules of passbar2.neighbor_stability."""
    order = list(label); i = order.index(center); ce = vals[center][1]; rows = []
    for j in (i - 1, i + 1):
        if 0 <= j < len(order):
            n, e = vals[order[j]]
            ok = n >= passbar2.NB_MIN_TRADES and e > passbar2.NB_FLOOR and ce > 0 and e >= passbar2.NB_MIN_RATIO * ce
            rows.append(dict(neighbor=order[j], n=n, expR=e, ok=bool(ok)))
    return dict(center=center, centerExpR=ce, neighbors=rows, PASS=bool(ce > 0 and rows and all(r['ok'] for r in rows)))

if __name__ == '__main__':
    src, cov = sys.argv[1], int(round(float(sys.argv[2]) * 100))
    rng = np.random.default_rng(SEED); out = dict(source=src, minCov=cov / 100)
    for win in ('dev', 'test', 'dec'):
        if os.path.exists(f'{OUT}/trades_{src}_cov{cov}_{win}.csv'):
            T, S = window(src, cov, win); out[win] = analyze_window(T, S, rng)
    # Neighbor stability on each available window (book-level expR at 0.05%).
    for win in ('dev', 'test'):
        if win in out:
            V = out[win]['variants']; g = lambda n: (V[n]['book5'].get('n', 0), V[n]['book5'].get('expR', float('nan')))
            nm = ['V2_vwap_rej_if_SPY_below_vwap_20m', 'V3_vwap_rej_if_SPY_below_vwap_30m', 'V4_vwap_rej_if_SPY_below_vwap_40m', 'V1_drop_vwap_rejection_short']
            vals = {k: g(k) for k in nm}
            out[win]['neighborB30'] = neighbor(vals, nm[1], nm[:3])
            out[win]['neighborA_drop'] = neighbor(vals, nm[3], nm[2:])    # ladder 40m -> drop
    # Walk-forward over the (b) family: grid N in {20,30,40}, rolling 6m train / 3m OOS, selection uses prior data only.
    if 'dev' in out and 'test' in out:
        D = pd.concat([window(src, cov, 'dev')[0], window(src, cov, 'test')[0]])
        D = D[D.cost == 0.0005]; byN = {n: D[D.variant == v][['date', 'r']] for v, n in NGRID.items()}
        run = lambda p, a, b: byN[p['N']][(byN[p['N']].date >= a) & (byN[p['N']].date <= b)]
        wf = passbar2.walk_forward(run, {'N': [20, 30, 40]}, '2024-06-01', '2026-11-30')
        out['walkForwardB'] = wf
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else f'{OUT}/summary_{src}_cov{cov}.json', 'w'), indent=1, default=str)
    for win in ('dev', 'test', 'dec'):
        if win not in out: continue
        print('==', win, out[win]['sessions'], 'sessions')
        for vn, r in out[win]['variants'].items():
            b, b10, v, rest = r['book5'], r['book10'], r['vwapRej5'], r['rest5']
            print(f"{vn:36s} book n={b.get('n')} exp={b.get('expR')} ci={b.get('ci95')} @10bp={b10.get('expR')} q+={r.get('quartersPositive')} | VWAPrej n={v.get('n')} exp={v.get('expR')} sumR={v.get('sumR')} | rest n={rest.get('n')} exp={rest.get('expR')} | d={r.get('deltaVsBaseline5')} | {'PASS' if r.get('mainBar', {}).get('PASS') else 'fail'}")
        for k in ('neighborB30', 'neighborA_drop'):
            if k in out[win]: print(k, out[win][k])
    if 'walkForwardB' in out: print('WF', out['walkForwardB']['pooled'], out['walkForwardB']['checks'], out['walkForwardB']['PASS'])
