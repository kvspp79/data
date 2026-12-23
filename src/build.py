#!/usr/bin/env python3
"""Zippto Night Owl — reproducible pipeline. One source of truth.
Raw CSVs in data/raw/ -> outputs/results.json + CSVs + docs/data.json.
Definitions: night = 00:00-04:00 IST; since launch >= 2026-09-28 00:00 IST;
cleaned delivered orders (deduped by order_id, test excluded); refunds are
negative '-R' rows attributed to the original delivered order.
Margin (brief/cost-sheet): 0.22*(GMV-discount)+delivery_fee - rider(hour)
- packaging - night-store allocation (incl. zero-order store-nights).
A refund-adjusted margin sensitivity is computed alongside.
"""
import json, math, sqlite3, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'outputs'; OUT.mkdir(exist_ok=True)
LAUNCH = pd.Timestamp('2026-09-28')
GM_RATE, PACK, STORE_NIGHT_COST = 0.22, 7.0, 2300.0
RNG = np.random.default_rng(20261224)

def r2(x): return round(float(x), 2)
def pct(x): return round(float(x) * 100, 2)
def inr(x, dec=2):
    return f"-₹{abs(x):,.{dec}f}" if x < 0 else f"₹{x:,.{dec}f}"

# ---------- load ----------
orders_raw = pd.read_csv(RAW / 'orders.csv', dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / 'customers.csv', dtype=str, keep_default_na=False)
assign = pd.read_csv(RAW / 'experiment_assignment.csv', dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / 'stores.csv', dtype=str, keep_default_na=False)
rider_cost = pd.read_csv(RAW / 'cost_rider_by_hour.csv').set_index('hour')['rider_cost_per_order'].to_dict()

o = orders_raw.copy()
for c in ['gmv', 'discount', 'delivery_fee', 'promised_minutes', 'delivered_minutes']:
    o[c] = pd.to_numeric(o[c], errors='coerce')
# timestamps: legacy_pos = UTC ('Z'), app = IST naive
app = pd.to_datetime(o.loc[o.source_system == 'app', 'created_at'])
leg = (pd.to_datetime(o.loc[o.source_system == 'legacy_pos', 'created_at'], utc=True)
       .dt.tz_convert('Asia/Kolkata').dt.tz_localize(None))
o['ist'] = pd.concat([app, leg]).sort_index()
o['hour'] = o.ist.dt.hour
o['is_utc_row'] = o.created_at.str.endswith('Z')
# canonical city from store dimension
store_city = dict(zip(stores.store_id, stores.city))
o['city_raw'] = o.city
o['city'] = o.store_id.map(store_city)
o['city_fixed'] = o.city_raw != o.city  # exact non-canonical spelling/case/space
o['is_test_bool'] = o.is_test == 'True'

raw_n = len(o)
utc_rows = int(o.is_utc_row.sum())
exact_dup = int(orders_raw.duplicated().sum())  # exact raw-row duplicates (string level)
# dedupe by order_id: pairs are identical on every business field; only city
# spelling and/or timestamp representation (UTC vs IST of same instant) differ.
o['src_rank'] = (o.source_system != 'app').astype(int)
dedup = o.sort_values(['order_id', 'src_rank']).drop_duplicates('order_id', keep='first').copy()
dup_removed = raw_n - len(dedup)

delivered = dedup[(dedup.status == 'DELIVERED') & (~dedup.is_test_bool)].copy()
refunds = dedup[(dedup.status == 'REFUNDED') & (~dedup.is_test_bool)].copy()
cancelled = dedup[(dedup.status == 'CANCELLED') & (~dedup.is_test_bool)].copy()
test_rows = dedup[dedup.is_test_bool].copy()

# refunds: '-R' suffix links to base delivered order; attribute to original
refunds['base_order_id'] = refunds.order_id.str.removesuffix('-R')
refunds['refund_abs'] = -refunds.gmv
ref_map = refunds.set_index('base_order_id')['refund_abs'].to_dict()
delivered['refund_abs'] = delivered.order_id.map(ref_map).fillna(0.0)
delivered['night'] = delivered.hour < 4
delivered['since_launch'] = delivered.ist >= LAUNCH
delivered['rider_cost'] = delivered.hour.map(rider_cost)
delivered['net_revenue'] = GM_RATE * (delivered.gmv - delivered.discount) + delivered.delivery_fee
delivered['variable_contribution'] = delivered.net_revenue - delivered.rider_cost - PACK
delivered['net_revenue_refund_adj'] = (GM_RATE * (delivered.gmv - delivered.refund_abs - delivered.discount)
                                       + delivered.delivery_fee)
delivered['variable_contribution_refund_adj'] = (delivered.net_revenue_refund_adj
                                                 - delivered.rider_cost - PACK)
delivered['on_time'] = delivered.delivered_minutes <= delivered.promised_minutes
delivered = delivered.merge(assign[['customer_id', 'experiment_group']], on='customer_id', how='left')
delivered['week_start'] = (delivered.ist - pd.to_timedelta(delivered.ist.dt.weekday, unit='d')).dt.normalize()
# launch-aligned weeks (Mon 28 Sep 2026 is a Monday)
def hour_band(h):
    if h < 4: return '00–04 Night'
    if h < 8: return '04–08 Early'
    if h < 12: return '08–12 Morning'
    if h < 16: return '12–16 Afternoon'
    if h < 20: return '16–20 Evening'
    return '20–24 Late evening'
delivered['hour_band'] = delivered.hour.map(hour_band)

sl = delivered[delivered.since_launch].copy()
night = sl[sl.night]; day = sl[~sl.night]

# store-night cost: every night-enabled store x every night since launch
night_stores = stores[stores.night_enabled == 'True']
n_nights = int((sl.ist.max().normalize() - LAUNCH).days) + 1
store_night_total = len(night_stores) * n_nights * STORE_NIGHT_COST
alloc_per_night_order = store_night_total / len(night)
city_alloc = {}
for city, grp in night.groupby('city'):
    n_stores_city = int((night_stores.city == city).sum())
    city_alloc[city] = n_stores_city * n_nights * STORE_NIGHT_COST / len(grp)
delivered['store_alloc'] = np.where(delivered.night & delivered.since_launch,
                                    delivered.city.map(city_alloc).fillna(alloc_per_night_order), 0.0)
delivered['contribution'] = delivered.variable_contribution - delivered.store_alloc
delivered['contribution_refund_adj'] = delivered.variable_contribution_refund_adj - delivered.store_alloc
sl = delivered[delivered.since_launch].copy(); night = sl[sl.night]; day = sl[~sl.night]

# ---------- 12 answers (Python) ----------
answers = {}
answers['q1_delivered_clean'] = int(len(delivered))
q2 = (sl.assign(net_gmv=sl.gmv - sl.refund_abs).groupby('city')['net_gmv'].sum()
      .sort_values(ascending=False))
answers['q2_net_gmv_by_city'] = {k: r2(v) for k, v in q2.items()}
answers['q3_night_share_pct'] = pct(len(night) / len(sl))
answers['q4_aov'] = {'night': r2(night.gmv.mean()), 'day': r2(day.gmv.mean())}
answers['q5_ontime_pct'] = {'night': pct(night.on_time.mean()), 'day': pct(day.on_time.mean())}
def margin_block(df):
    return {'brief': r2(df.contribution.mean()), 'refund_adjusted': r2(df.contribution_refund_adj.mean()),
            'variable_only': r2(df.variable_contribution.mean())}
answers['q6_margin_per_order'] = {'night': margin_block(night), 'day': margin_block(day)}
city_night_margin = night.groupby('city').contribution.mean().sort_values()
answers['q7_worst_city'] = {'city': str(city_night_margin.index[0]),
                            'margin_per_night_order': r2(city_night_margin.iloc[0]),
                            'all_cities': {k: r2(v) for k, v in city_night_margin.items()}}
nc = night.groupby('customer_id').size()
answers['q8_night_repeat'] = {'customers': int(len(nc)), 'repeat_customers': int((nc >= 2).sum()),
                              'repeat_rate_pct': pct((nc >= 2).mean())}
answers['q9_refund_rate_pct'] = {'night': pct(night.refund_abs.sum() / night.gmv.sum()),
                                 'day': pct(day.refund_abs.sum() / day.gmv.sum())}
answers['q10_duplicates_removed'] = int(dup_removed)
answers['q11_utc_rows'] = int(utc_rows)
user_night = assign.set_index('customer_id').copy()
cnt = night.groupby('customer_id').size()
user_night['night_orders'] = cnt.reindex(user_night.index).fillna(0)
g = user_night.groupby('experiment_group')['night_orders']
q12 = {k: float(v) for k, v in g.mean().items()}
answers['q12_experiment'] = {'free_delivery_per_user': round(q12['free_delivery'], 4),
                             'control_per_user': round(q12['control'], 4),
                             'lift_pct': pct(q12['free_delivery'] / q12['control'] - 1)}

# ---------- data quality ledger ----------
dq = [
    {'issue': 'Duplicate order rows (same order_id from app + legacy POS; identical business fields, differing only in city spelling and/or UTC-vs-IST timestamp of the same instant)',
     'rows': int(dup_removed), 'fix': 'Keep one row per order_id (prefer app record). Exact raw-row duplicate subset: %d rows; exact-match dedupe alone would keep %d copies.' % (exact_dup, dup_removed - exact_dup)},
    {'issue': 'Timestamps in UTC (legacy_pos, Z suffix) mixed with IST (app)',
     'rows': int(utc_rows), 'fix': 'Convert UTC to IST (+5:30) before applying the 00:00\u201304:00 night window. All 102,224 legacy_pos rows are UTC; all app rows are IST.'},
    {'issue': 'City spelling variants (Bombay, Bangalore, BLR, Gurgaon, Hyd, lower-case, trailing spaces)',
     'rows': int(o.city_fixed.sum()), 'fix': 'Canonical city taken from the store dimension (store_id \u2192 city). %d raw rows (%d after dedupe) are not spelled exactly as the canonical city.' % (int(o.city_fixed.sum()), int((dedup.city_raw != dedup.city).sum()))},
    {'issue': 'Test orders (is_test=True, customer C_TEST_QA, GMV \u20b91)',
     'rows': int(len(test_rows)), 'fix': 'Excluded from all analysis. 917 raw test rows = 900 unique test orders after dedupe (17 were duplicate copies).'},
    {'issue': 'Refund rows (status REFUNDED, negative GMV, order_id with -R suffix, timestamped exactly 6h after the original order)',
     'rows': int(len(refunds)), 'fix': 'Linked to base delivered order; attributed to the original order city/night band/launch window, never counted as orders. 10,128 raw refund rows = 10,005 after dedupe; every refund links to a delivered base order.'},
    {'issue': 'Cancelled orders', 'rows': int(len(cancelled)),
     'fix': 'Excluded; answers are on delivered orders only. 8,793 raw cancelled rows; 8,691 after dedupe, of which 31 are test orders counted in the test row above, leaving 8,661 in the bridge.'},
    {'issue': 'Missing delivered_minutes', 'rows': int(dedup.delivered_minutes.isna().sum()),
     'fix': 'After dedupe: only on cancelled (8,691) and refund (10,005) rows; every delivered order has a delivery time, so on-time %% is complete. Raw missing count incl. duplicates: %d.' % int(o.delivered_minutes.isna().sum())},
    {'issue': 'Discount greater than GMV on delivered rows', 'rows': int(((dedup.discount > dedup.gmv) & (dedup.status == 'DELIVERED')).sum()),
     'fix': 'All such delivered rows are \u20b91 test orders; none remain after test exclusion. (Refund rows have negative GMV and zero discount, so they are not counted here.)'},
]
bridge = {'raw_rows': raw_n, 'duplicates_removed': int(dup_removed), 'after_dedupe': int(len(dedup)),
          'test_orders_removed': int(len(test_rows)), 'cancelled_removed': int(len(cancelled)),
          'refund_rows_separated': int(len(refunds)), 'clean_delivered': int(len(delivered))}

# ---------- unit economics ----------
def waterfall(df, store_alloc_mean):
    return [
        {'label': 'GMV', 'value': r2(df.gmv.mean())},
        {'label': 'Discount', 'value': r2(-df.discount.mean())},
        {'label': 'Net revenue (22% + fee)', 'value': r2(df.net_revenue.mean())},
        {'label': 'Rider', 'value': r2(-df.rider_cost.mean())},
        {'label': 'Packaging', 'value': -PACK},
        {'label': 'Night store', 'value': r2(-store_alloc_mean)},
        {'label': 'Contribution', 'value': r2(df.contribution.mean())},
    ]
city_rows = []
for city in sorted(sl.city.unique()):
    csl, cn, cd = sl[sl.city == city], night[night.city == city], day[day.city == city]
    city_rows.append({'city': city, 'orders': int(len(csl)), 'night_orders': int(len(cn)),
                      'net_gmv': r2(csl.gmv.sum() - csl.refund_abs.sum()),
                      'night_aov': r2(cn.gmv.mean()), 'day_aov': r2(cd.gmv.mean()),
                      'night_margin_per_order': r2(cn.contribution.mean()),
                      'night_margin_refund_adj': r2(cn.contribution_refund_adj.mean()),
                      'day_margin_per_order': r2(cd.contribution.mean()),
                      'ontime_night_pct': pct(cn.on_time.mean()), 'ontime_day_pct': pct(cd.on_time.mean()),
                      'refund_night_pct': pct(cn.refund_abs.sum() / cn.gmv.sum()),
                      'store_alloc_per_night_order': r2(city_alloc[city]),
                      'night_orders_per_store_night': round(len(cn) / (int((night_stores.city == city).sum()) * n_nights), 2)})
band_rows = []
for band, grp in sl.groupby('hour_band'):
    band_rows.append({'band': band, 'orders': int(len(grp)), 'gmv': r2(grp.gmv.sum()),
                      'aov': r2(grp.gmv.mean()), 'margin_per_order': r2(grp.contribution.mean()),
                      'ontime_pct': pct(grp.on_time.mean())})
band_order = ['00–04 Night', '04–08 Early', '08–12 Morning', '12–16 Afternoon', '16–20 Evening', '20–24 Late evening']
band_rows.sort(key=lambda x: band_order.index(x['band']))
weekly = []
for wk, grp in sl.groupby('week_start'):
    wn, wd = grp[grp.night], grp[~grp.night]
    wk_store_cost = len(night_stores) * 7 * STORE_NIGHT_COST
    weekly.append({'week_start': str(wk.date()), 'night_orders': int(len(wn)), 'day_orders': int(len(wd)),
                   'night_gmv': r2(wn.gmv.sum()),
                   'night_margin_per_order': r2(wn.variable_contribution.mean() - wk_store_cost / max(len(wn), 1)),
                   'ontime_night_pct': pct(wn.on_time.mean()) if len(wn) else None})
# break-even
var_per_night = float(night.variable_contribution.mean())
be_orders_per_store_night = STORE_NIGHT_COST / var_per_night if var_per_night > 0 else None
actual_op_sn = len(night) / (len(night_stores) * n_nights)
breakeven = {'variable_contribution_per_night_order': r2(var_per_night),
             'actual_orders_per_store_night': round(actual_op_sn, 2),
             'breakeven_orders_per_store_night': round(be_orders_per_store_night, 2) if be_orders_per_store_night else None,
             'store_cost_total': r2(store_night_total), 'n_nights': n_nights,
             'night_enabled_stores': int(len(night_stores)),
             'alloc_per_night_order': r2(alloc_per_night_order),
             'fee_needed_per_night_order': r2(max(0.0, -float(night.contribution.mean()))),
             'aov_needed': r2(float(night.gmv.mean()) + max(0.0, -float(night.contribution.mean())) / GM_RATE)}

# ---------- experiment ----------
def welch(a, b):
    t, p = stats.ttest_ind(a, b, equal_var=False)
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    diff = a.mean() - b.mean()
    return {'diff': float(diff), 'ci_low': float(diff - 1.96 * se), 'ci_high': float(diff + 1.96 * se),
            'p_value': float(p)}
def boot_ratio(a, b, n=4000):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ratios = []
    for _ in range(n):
        ratios.append(RNG.choice(a, len(a)).mean() / RNG.choice(b, len(b)).mean() - 1)
    return float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))
free_u = user_night[user_night.experiment_group == 'free_delivery']
ctrl_u = user_night[user_night.experiment_group == 'control']
exp_welch = welch(free_u.night_orders, ctrl_u.night_orders)
lift_ci = boot_ratio(free_u.night_orders.values, ctrl_u.night_orders.values)
# per-user margins (night orders since launch)
for col in ['contribution', 'variable_contribution', 'contribution_refund_adj']:
    s = night.groupby('customer_id')[col].sum()
    user_night[col + '_per_user'] = s.reindex(user_night.index).fillna(0.0)
exp_groups = []
for grp_name, uu in [('free_delivery', free_u), ('control', ctrl_u)]:
    oo = night[night.experiment_group == grp_name]
    exp_groups.append({'group': grp_name, 'assigned_users': int(len(uu)),
                       'converters': int((uu.night_orders > 0).sum()),
                       'conversion_pct': pct((uu.night_orders > 0).mean()),
                       'night_orders_per_user': round(float(uu.night_orders.mean()), 4),
                       'orders_per_converter': round(float(uu.loc[uu.night_orders > 0, 'night_orders'].mean()), 3),
                       'aov': r2(oo.gmv.mean()), 'margin_per_order': r2(oo.contribution.mean()),
                       'variable_margin_per_order': r2(oo.variable_contribution.mean()),
                       'margin_per_user': round(float(user_night[user_night.experiment_group == grp_name]['contribution_per_user'].mean()), 2),
                       'variable_margin_per_user': round(float(user_night[user_night.experiment_group == grp_name]['variable_contribution_per_user'].mean()), 2),
                       'refund_adj_margin_per_user': round(float(user_night[user_night.experiment_group == grp_name]['contribution_refund_adj_per_user'].mean()), 2),
                       'avg_delivery_fee_night': r2(oo.delivery_fee.mean())})
# effect sizes with uncertainty for every M4 outcome
def effect(a, b, scale=1.0, dec=4):
    w = welch(np.asarray(a, float), np.asarray(b, float))
    return {'free': round(float(np.mean(a)) * scale, dec), 'control': round(float(np.mean(b)) * scale, dec),
            'diff': round(w['diff'] * scale, dec), 'ci_low': round(w['ci_low'] * scale, dec),
            'ci_high': round(w['ci_high'] * scale, dec), 'p_value': w['p_value']}
fu = user_night[user_night.experiment_group == 'free_delivery']
cu = user_night[user_night.experiment_group == 'control']
exp_effects = {
    'conversion_pp': effect((fu.night_orders > 0).astype(float), (cu.night_orders > 0).astype(float), 100, 2),
    'orders_per_user': effect(fu.night_orders, cu.night_orders),
    'orders_per_converter_descriptive': effect(fu.loc[fu.night_orders > 0, 'night_orders'],
                                               cu.loc[cu.night_orders > 0, 'night_orders'], 1, 3),
    'aov_per_order': effect(night[night.experiment_group == 'free_delivery'].gmv,
                            night[night.experiment_group == 'control'].gmv, 1, 2),
    'margin_per_user': effect(fu.contribution_per_user, cu.contribution_per_user, 1, 2),
    'variable_margin_per_user': effect(fu.variable_contribution_per_user, cu.variable_contribution_per_user, 1, 2),
}
# balance: pre-launch behaviour + city + signup
pre = delivered[~delivered.since_launch]
pre_user = pre.groupby('customer_id').agg(pre_orders=('order_id', 'count'), pre_gmv=('gmv', 'sum'))
bal = assign.set_index('customer_id').join(pre_user).fillna({'pre_orders': 0, 'pre_gmv': 0})
bal = bal.join(customers.set_index('customer_id')[['city', 'signup_date']])
bal['tenure_days'] = (LAUNCH - pd.to_datetime(bal.signup_date)).dt.days
balance = []
for metric in ['pre_orders', 'pre_gmv', 'tenure_days']:
    a = bal[bal.experiment_group == 'free_delivery'][metric].astype(float)
    b = bal[bal.experiment_group == 'control'][metric].astype(float)
    smd = (a.mean() - b.mean()) / math.sqrt((a.var() + b.var()) / 2)
    balance.append({'metric': metric, 'free': round(float(a.mean()), 3), 'control': round(float(b.mean()), 3),
                    'smd': round(float(smd), 4)})
city_bal = pd.crosstab(bal.city, bal.experiment_group, normalize='columns') * 100
# weekly novelty
exp_weekly = []
for wk, grp in night.groupby('week_start'):
    f = grp[grp.experiment_group == 'free_delivery'].shape[0] / len(free_u)
    c = grp[grp.experiment_group == 'control'].shape[0] / len(ctrl_u)
    exp_weekly.append({'week_start': str(wk.date()), 'free_orders_per_user': round(f, 4),
                       'control_orders_per_user': round(c, 4), 'lift_pct': pct(f / c - 1)})
experiment = {'groups': exp_groups, 'lift_pct': answers['q12_experiment']['lift_pct'],
              'lift_ci_low_pct': pct(lift_ci[0]), 'lift_ci_high_pct': pct(lift_ci[1]),
              'diff_per_user': round(exp_welch['diff'], 4),
              'diff_ci': [round(exp_welch['ci_low'], 4), round(exp_welch['ci_high'], 4)],
              'p_value': exp_welch['p_value'], 'balance': balance,
              'city_mix_pct': {k: {g2: round(float(v), 2) for g2, v in row.items()} for k, row in city_bal.iterrows()},
              'weekly': exp_weekly, 'effects': exp_effects,
              'fee_compliance': 'Free-delivery night orders all paid ₹0 fee; control night orders all paid ₹25; day fee ₹15 in both groups.'}

# ---------- bonus: halo (DiD on daytime orders/user) ----------
day_post = day.groupby('customer_id').size()
day_pre = pre.groupby('customer_id').size()
halo_u = assign.set_index('customer_id').copy()
halo_u['day_pre'] = day_pre.reindex(halo_u.index).fillna(0)
halo_u['day_post'] = day_post.reindex(halo_u.index).fillna(0)
halo_u['change'] = halo_u.day_post - halo_u.day_pre
hf = halo_u[halo_u.experiment_group == 'free_delivery']; hc = halo_u[halo_u.experiment_group == 'control']
halo_w = welch(hf.change, hc.change); halo_post_w = welch(hf.day_post, hc.day_post)
halo = {'rows': [
            {'metric': 'Day orders/user, 8w pre-launch', 'free': round(float(hf.day_pre.mean()), 4),
             'control': round(float(hc.day_pre.mean()), 4), 'diff': round(float(hf.day_pre.mean() - hc.day_pre.mean()), 4)},
            {'metric': 'Day orders/user, 8w post-launch', 'free': round(float(hf.day_post.mean()), 4),
             'control': round(float(hc.day_post.mean()), 4), 'diff': round(halo_post_w['diff'], 4),
             'ci_low': round(halo_post_w['ci_low'], 4), 'ci_high': round(halo_post_w['ci_high'], 4),
             'p_value': halo_post_w['p_value']},
            {'metric': 'DiD (post-pre change, free-control)', 'free': round(float(hf.change.mean()), 4),
             'control': round(float(hc.change.mean()), 4), 'diff': round(halo_w['diff'], 4),
             'ci_low': round(halo_w['ci_low'], 4), 'ci_high': round(halo_w['ci_high'], 4),
             'p_value': halo_w['p_value']}],
        'summary': 'ITT comparison by randomised group; pre-period is the 8 weeks before launch (day orders only, night did not exist).'}

# ---------- bonus: forecast (DOW + trend, backtested) ----------
daily = night.groupby(night.ist.dt.normalize()).size().reindex(
    pd.date_range(LAUNCH, LAUNCH + pd.Timedelta(days=n_nights - 1), freq='D'), fill_value=0)
def design(dates, t0):
    t = np.array([(d - t0).days for d in dates], float)
    dow = np.array([d.weekday() for d in dates])
    X = [np.ones(len(dates)), t / 7.0]
    for k in range(1, 7): X.append((dow == k).astype(float))
    return np.column_stack(X)
y = daily.values.astype(float); dates = daily.index
# backtest: train 42d, test 14d; choose model by MAPE (honest selection)
X = design(dates, dates[0])
beta, *_ = np.linalg.lstsq(X[:42], np.log(y[:42]), rcond=None)
pred_trend_bt = np.exp(X[42:] @ beta)
naive_bt = np.tile(y[35:42], 2)
dow_bt = np.tile((y[28:35] + y[35:42]) / 2, 2)
ens_bt = (pred_trend_bt + naive_bt) / 2
mape = lambda a, p: float(np.mean(np.abs(a - p) / a) * 100)
candidates = {'trend_dow': mape(y[42:], pred_trend_bt), 'naive_last_week': mape(y[42:], naive_bt),
              'dow_mean_2wk': mape(y[42:], dow_bt), 'ensemble_trend_naive': mape(y[42:], ens_bt)}
chosen = min(candidates, key=candidates.get)
beta_all, *_ = np.linalg.lstsq(X, np.log(y), rcond=None)
resid = np.log(y) - X @ beta_all
future_dates = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=28, freq='D')
Xf = design(future_dates, dates[0])
trend_point = np.exp(Xf @ beta_all)
naive_point = np.tile(y[-7:], 4)
dow_point = np.tile((y[-14:-7] + y[-7:]) / 2, 4)
point = {'trend_dow': trend_point, 'naive_last_week': naive_point,
         'dow_mean_2wk': dow_point, 'ensemble_trend_naive': (trend_point + naive_point) / 2}[chosen]
sims = np.exp(np.log(point)[None, :] + RNG.choice(resid, size=(4000, 28)))
forecast = []
for w in range(4):
    wk_dates = future_dates[w * 7:(w + 1) * 7]
    wk_sims = sims[:, w * 7:(w + 1) * 7].sum(axis=1)
    forecast.append({'week_start': str(wk_dates[0].date()), 'actual': None,
                     'forecast': int(round(point[w * 7:(w + 1) * 7].sum())),
                     'low': int(round(np.percentile(wk_sims, 10))),
                     'high': int(round(np.percentile(wk_sims, 90)))})
actual_weekly = [{'week_start': str(dates[i].date()), 'actual': int(y[i:i + 7].sum()),
                  'forecast': None, 'low': None, 'high': None} for i in range(0, 56, 7)]
forecast_block = {'series': actual_weekly + forecast,
                  'backtest': {'candidates_mape_pct': {k: round(v, 2) for k, v in candidates.items()},
                               'chosen_model': chosen,
                               'note': 'Train first 6 weeks, test last 2 weeks; model chosen by lowest MAPE.'},
                  'trend_pct_per_week': round(float((math.exp(beta_all[1]) - 1) * 100), 2)}

# ---------- ambiguity sensitivities (answer-key risk audit) ----------
ref_sl = refunds[refunds.ist >= LAUNCH]
q2_alt = (sl.groupby('city').gmv.sum() - ref_sl.groupby('city')['refund_abs'].sum()).sort_values(ascending=False)
global_alloc_margin = {c: r2(g.variable_contribution.mean() - alloc_per_night_order)
                       for c, g in night.groupby('city')}
sensitivity = {
    'q2_refund_by_refund_date': {k: r2(v) for k, v in q2_alt.items()},
    'q2_note': 'Headline attributes refunds to the original order (city/band/launch window). '
               'Attributing by refund timestamp instead moves only ~Rs 3k per city; ranking unchanged.',
    'q7_global_store_alloc_margin': global_alloc_margin,
    'q7_note': 'Headline allocates each city\'s own night-store cost within that city (cost sheet: '
               'spread over that store-night\'s orders) -> Hyderabad worst. Pooling store cost nationally '
               'per night order would make Gurugram worst; the city-incurred cost view is the decision-relevant one.',
    'aov_net_of_refunds': {'night': r2((night.gmv - night.refund_abs).mean()),
                           'day': r2((day.gmv - day.refund_abs).mean())},
    'ontime_strict_less_than_pct': {'night': pct((night.delivered_minutes < night.promised_minutes).mean()),
                                    'day': pct((day.delivered_minutes < day.promised_minutes).mean())},
    'ontime_note': 'On-time = delivered <= promised (15 min night, 10 min day, so night/day promises differ). '
                   'Strict < is shown for transparency; <= is the standard reading of "within".',
    'store_nights_with_zero_orders': int(len(night_stores) * n_nights
                                         - night.groupby(['store_id', night.ist.dt.normalize()]).ngroups),
}
# ---------- robustness: sensitivity, margin CI, store ranking, playbook ----------
base_margin = float(night.contribution.mean())
avg_fee, avg_rider = float(night.delivery_fee.mean()), float(night.rider_cost.mean())
def sens_row(lever, change, delta_adverse, delta_favourable, breakeven_alone):
    return {'lever': lever, 'change': change,
            'margin_adverse': r2(base_margin + delta_adverse),
            'margin_favourable': r2(base_margin + delta_favourable),
            'swing': r2(abs(delta_favourable - delta_adverse)),
            'breakeven_alone': breakeven_alone}
tornado = [
    sens_row('Orders per store-night', '±20% volume, same 16 stores',
             alloc_per_night_order - alloc_per_night_order / 0.8,
             alloc_per_night_order - alloc_per_night_order / 1.2,
             f"{be_orders_per_store_night:.2f} orders/store-night (now {actual_op_sn:.2f})"),
    sens_row('Night store cost', '±20% of ₹2,300/store-night',
             -0.2 * alloc_per_night_order, 0.2 * alloc_per_night_order,
             f"₹{STORE_NIGHT_COST * var_per_night / alloc_per_night_order:,.0f}/store-night "
             f"({(1 - var_per_night / alloc_per_night_order) * 100:.1f}% lower)"),
    sens_row('Rider cost', '±20% of night rider cost/order',
             -0.2 * avg_rider, 0.2 * avg_rider,
             f"₹{avg_rider + base_margin:,.2f}/order ({-base_margin / avg_rider * 100:.1f}% lower)"),
    sens_row('Basket size (AOV)', '±10% of night AOV',
             -GM_RATE * 0.1 * float(night.gmv.mean()), GM_RATE * 0.1 * float(night.gmv.mean()),
             f"AOV ₹{breakeven['aov_needed']:,.2f} "
             f"({(breakeven['aov_needed'] / float(night.gmv.mean()) - 1) * 100:.1f}% higher)"),
    sens_row('Delivery fee', '±₹10/order',
             -10.0, 10.0,
             f"avg fee ₹{avg_fee - base_margin:,.2f}/order (+₹{-base_margin:,.2f})"),
]
tornado.sort(key=lambda x: -x['swing'])
# Cluster bootstrap CI for night margin/order: resample store-nights (the
# unit that carries the fixed ₹2,300 cost), not individual orders.
sn = night.groupby(['store_id', night.ist.dt.normalize()]).agg(
    var_sum=('variable_contribution', 'sum'), orders=('order_id', 'count')).reset_index()
# include any zero-order store-nights so the fixed cost is never dropped
all_sn = pd.MultiIndex.from_product(
    [night_stores.store_id, pd.date_range(LAUNCH, periods=n_nights, freq='D')],
    names=['store_id', 'ist']).to_frame(index=False)
sn = all_sn.merge(sn, on=['store_id', 'ist'], how='left').fillna({'var_sum': 0.0, 'orders': 0})
sn_var, sn_orders = sn.var_sum.values, sn.orders.values.astype(float)
boot_idx = RNG.integers(0, len(sn), size=(4000, len(sn)))
boot_margin = (sn_var[boot_idx].sum(axis=1) - STORE_NIGHT_COST * len(sn)) / sn_orders[boot_idx].sum(axis=1)
margin_ci = {'estimate': r2(base_margin),
             'ci_low': r2(np.percentile(boot_margin, 2.5)),
             'ci_high': r2(np.percentile(boot_margin, 97.5)),
             'method': 'Cluster bootstrap over %d store-nights (4,000 resamples, seeded): '
                       'each resampled store-night carries its full ₹2,300 cost, so the interval '
                       'reflects store-night density risk, not just order mix.' % len(sn),
             'prob_margin_positive_pct': pct(float((boot_margin > 0).mean()))}
# store-level night ranking (own store cost charged to own orders)
store_rows = []
for _, s in night_stores.iterrows():
    g = night[night.store_id == s.store_id]
    op_sn = len(g) / n_nights
    total = float(g.variable_contribution.sum()) - n_nights * STORE_NIGHT_COST
    m_order = total / len(g) if len(g) else None
    action = ('Keep' if m_order is not None and m_order >= 0
              else 'Watch — fee/min-basket first' if m_order is not None and m_order >= -15
              else 'Shrink first')
    store_rows.append({'store_id': s.store_id, 'city': s.city, 'night_orders': int(len(g)),
                       'orders_per_store_night': round(op_sn, 2),
                       'gap_to_breakeven_per_night': round(be_orders_per_store_night - op_sn, 2),
                       'night_aov': r2(g.gmv.mean()) if len(g) else None,
                       'variable_per_order': r2(g.variable_contribution.mean()) if len(g) else None,
                       'margin_per_order': r2(m_order) if m_order is not None else None,
                       'total_contribution': r2(total), 'action': action})
store_rows.sort(key=lambda x: x['margin_per_order'])
city_store_summary = []
for city in sorted(night_stores.city.unique()):
    rows = [x for x in store_rows if x['city'] == city]
    city_store_summary.append({'city': city, 'night_stores': len(rows),
                               'keep': sum(x['action'] == 'Keep' for x in rows),
                               'watch': sum(x['action'].startswith('Watch') for x in rows),
                               'shrink_first': sum(x['action'] == 'Shrink first' for x in rows),
                               'best_store': max(rows, key=lambda x: x['margin_per_order'])['store_id'],
                               'worst_store': min(rows, key=lambda x: x['margin_per_order'])['store_id']})
# fee/min-basket test sizing: users per arm to detect ₹10 margin/user (80% power)
sd_margin_user = float(user_night['contribution_per_user'].std(ddof=1))
n_per_arm = int(math.ceil(2 * (1.96 + 0.84) ** 2 * sd_margin_user ** 2 / 10.0 ** 2))
playbook = {
    'test_design': {'arms': ['A: ₹25 flat night fee', 'B: ₹15 fee + ₹549 minimum basket',
                             'C: current pricing (control)'],
                    'randomisation': 'By user, stratified by city; 4 full weeks so weekday/weekend mix matches.',
                    'primary_metric': 'Contribution margin per assigned user (all assigned users, incl. zero orders).',
                    'users_per_arm_for_rs10_margin_user': n_per_arm,
                    'margin_per_user_sd': r2(sd_margin_user)},
    'phases': [
        {'phase': 'Days 0–30 — stop the leak',
         'actions': ['End blanket free delivery; keep the ₹25 control fee as the default night fee.',
                     'Freeze new night stores; publish the store ranking to city teams.',
                     'Start the fee/min-basket test in Bengaluru and Mumbai only.'],
         'guardrails': 'Night on-time ≥ 75%, refund rate ≤ 3.5% of GMV, conversion drop vs control < 3 pp.',
         'kill_criteria': 'Stop an arm early if margin/user is below control after 2 weeks with the CI fully below zero.'},
        {'phase': 'Days 31–60 — shrink where density cannot pay',
         'actions': ['Cut night hours or close the Shrink-first stores in Hyderabad and Gurugram; '
                     'move their demand to the nearest kept store.',
                     'Roll the winning fee arm to Hyderabad/Gurugram kept stores only.',
                     'Re-measure orders/store-night weekly against the 47.22 break-even.'],
         'guardrails': 'Kept stores stay ≥ 40 orders/store-night; day orders/user does not fall (halo check).',
         'kill_criteria': 'Any kept store below 35 orders/store-night for 2 straight weeks loses night hours.'},
        {'phase': 'Days 61–90 — scale only what pays',
         'actions': ['Expand night only in stores at/above break-even density for 4 straight weeks.',
                     'Negotiate rider/store cost using the sensitivity table: volume density first, '
                     'store cost second.',
                     'Decide city by city: keep, shrink, or exit night, with margin/user as the score.'],
         'guardrails': 'Night margin/order ≥ ₹0 in each kept city; repeat rate does not drop below 80%.',
         'kill_criteria': 'Exit night in any city still below −₹10/order after fee + shrink actions.'},
    ]}
robustness = {'base_margin_per_order': r2(base_margin), 'tornado': tornado,
              'margin_ci': margin_ci, 'store_ranking': store_rows,
              'city_store_summary': city_store_summary, 'playbook': playbook,
              'interpretation': 'No single plausible lever closes the ₹21.52 gap alone: even +20% volume, '
                                '−20% store cost or +₹10 fee leaves night negative. Density '
                                '(orders/store-night) and store cost move margin most, so the fix is a '
                                'combination — fee/min-basket plus fewer, denser night stores.'}

# ---------- bonus prediction: city forecast + scenario margin ----------
# City-level next-4-week night demand, each city forecast with the same four
# candidate methods as the national forecast. Method per city is chosen by
# rolling-origin backtest (train 4w -> predict 2w, train 6w -> predict 2w),
# scored on weekly totals because the forecast is used weekly. City weekly
# forecasts are then scaled to add up exactly to the national forecast
# (hierarchical reconciliation), so the dashboard never shows two totals.
def _candidate_preds(y, X, train, horizon_dates_X, t0):
    beta_c, *_ = np.linalg.lstsq(X[:train], np.log(y[:train]), rcond=None)
    trend_p = np.exp(horizon_dates_X @ beta_c)
    naive_p = np.tile(y[train - 7:train], int(np.ceil(len(horizon_dates_X) / 7)))[:len(horizon_dates_X)]
    dow_p = np.tile((y[train - 14:train - 7] + y[train - 7:train]) / 2,
                    int(np.ceil(len(horizon_dates_X) / 7)))[:len(horizon_dates_X)]
    return {'trend_dow': trend_p, 'naive_last_week': naive_p,
            'dow_mean_2wk': dow_p, 'ensemble_trend_naive': (trend_p + naive_p) / 2}
city_order = [c['city'] for c in sorted(city_rows, key=lambda c: -c['night_orders'])]
national_weekly_fc = [f['forecast'] for f in forecast]
city_fc_raw = {}
for city in city_order:
    g = night[night.city == city]
    daily_c = g.groupby(g.ist.dt.normalize()).size().reindex(dates, fill_value=0)
    yc = daily_c.values.astype(float)
    # rolling-origin backtest, weekly-total MAPE + daily MAPE for honesty
    bt = {m: {'weekly': [], 'daily': []} for m in
          ['trend_dow', 'naive_last_week', 'dow_mean_2wk', 'ensemble_trend_naive']}
    for train in (28, 42):
        preds = _candidate_preds(yc, X, train, X[train:train + 14], dates[0])
        actual_wk = [yc[train:train + 7].sum(), yc[train + 7:train + 14].sum()]
        for m, p in preds.items():
            pred_wk = [p[:7].sum(), p[7:14].sum()]
            bt[m]['weekly'].append(float(np.mean([abs(a - q) / a for a, q in zip(actual_wk, pred_wk)]) * 100))
            bt[m]['daily'].append(mape(yc[train:train + 14], p))
    bt_summary = {m: {'weekly_mape_pct': round(float(np.mean(v['weekly'])), 2),
                      'daily_mape_pct': round(float(np.mean(v['daily'])), 2)}
                  for m, v in bt.items()}
    chosen_c = min(bt_summary, key=lambda m: bt_summary[m]['weekly_mape_pct'])
    point_c = _candidate_preds(yc, X, len(yc), Xf, dates[0])[chosen_c]
    beta_c, *_ = np.linalg.lstsq(X, np.log(yc), rcond=None)
    resid_c = np.log(yc) - X @ beta_c
    sims_c = np.exp(np.log(point_c)[None, :] + RNG.choice(resid_c, size=(4000, 28)))
    weekly_c = []
    for w in range(4):
        wk_sims = sims_c[:, w * 7:(w + 1) * 7].sum(axis=1)
        weekly_c.append({'week_start': forecast[w]['week_start'],
                         'forecast_raw': float(point_c[w * 7:(w + 1) * 7].sum()),
                         'low_raw': float(np.percentile(wk_sims, 10)),
                         'high_raw': float(np.percentile(wk_sims, 90))})
    city_fc_raw[city] = {'chosen_model': chosen_c, 'backtest': bt_summary, 'weekly': weekly_c,
                         'variable_per_order': float(g.variable_contribution.mean()),
                         'avg_fee': float(g.delivery_fee.mean())}
# reconcile city weeks to the national forecast week by week
city_forecast = []
for city in city_order:
    raw = city_fc_raw[city]
    weekly_out = []
    for w in range(4):
        city_sum_raw = sum(city_fc_raw[c]['weekly'][w]['forecast_raw'] for c in city_order)
        scale = national_weekly_fc[w] / city_sum_raw
        weekly_out.append({'week_start': raw['weekly'][w]['week_start'],
                           'forecast': int(round(raw['weekly'][w]['forecast_raw'] * scale)),
                           'low': int(round(raw['weekly'][w]['low_raw'] * scale)),
                           'high': int(round(raw['weekly'][w]['high_raw'] * scale))})
    total_fc = sum(x['forecast'] for x in weekly_out)
    do_nothing_margin = raw['variable_per_order'] - 4 * 28 * STORE_NIGHT_COST / total_fc
    city_forecast.append({'city': city, 'chosen_model': raw['chosen_model'],
                          'backtest_weekly_mape_pct': raw['backtest'][raw['chosen_model']]['weekly_mape_pct'],
                          'backtest_daily_mape_pct': raw['backtest'][raw['chosen_model']]['daily_mape_pct'],
                          'backtest_all_models': raw['backtest'],
                          'weekly': weekly_out, 'next_4wk_orders': total_fc,
                          'next_4wk_low': sum(x['low'] for x in weekly_out),
                          'next_4wk_high': sum(x['high'] for x in weekly_out),
                          'variable_per_order': r2(raw['variable_per_order']),
                          'avg_fee': r2(raw['avg_fee']),
                          'do_nothing_margin_per_order': r2(do_nothing_margin)})
# exact reconciliation after rounding: largest city absorbs the ±few orders
for w in range(4):
    residual = national_weekly_fc[w] - sum(cf['weekly'][w]['forecast'] for cf in city_forecast)
    if residual:
        big = max(city_forecast, key=lambda cf: cf['weekly'][w]['forecast'])
        big['weekly'][w]['forecast'] += residual
        big['next_4wk_orders'] += residual
        big['do_nothing_margin_per_order'] = r2(
            big['variable_per_order'] - 4 * 28 * STORE_NIGHT_COST / big['next_4wk_orders'])
# Fee demand response from the experiment itself: if everyone paid the ₹25
# control fee, orders/user would move from today's blended rate (half free,
# half control) toward the control rate. Central estimate uses the last
# 4 weeks (novelty mostly faded); full-period ratio is the cautious bound.
def _fee_factor(weekly_rows):
    free_rate = sum(w['free_orders_per_user'] for w in weekly_rows)
    ctrl_rate = sum(w['control_orders_per_user'] for w in weekly_rows)
    n_free = sum(1 for x in exp_groups if x['group'] == 'free_delivery')
    blended = (free_rate * len(free_u) + ctrl_rate * len(ctrl_u)) / (len(free_u) + len(ctrl_u))
    return ctrl_rate / blended
fee_factor_central = _fee_factor(exp_weekly[-4:])
fee_factor_cautious = _fee_factor(exp_weekly)
SHRINK_CITIES = ['Hyderabad', 'Gurugram']
RETAIN_CENTRAL, RETAIN_LOW = 0.85, 0.70
def _scenario(name, order_scale, fee25, stores_by_city, retain):
    orders = var_total = 0.0
    for cf in city_forecast:
        o = cf['next_4wk_orders'] * order_scale
        if cf['city'] in SHRINK_CITIES:
            o *= retain
        var = cf['variable_per_order'] + ((25.0 - cf['avg_fee']) if fee25 else 0.0)
        orders += o; var_total += o * var
    store_cost = sum(stores_by_city.values()) * 28 * STORE_NIGHT_COST
    total = var_total - store_cost
    return {'scenario': name, 'orders_4wk': int(round(orders)),
            'margin_per_order': r2(total / orders), 'total_contribution_4wk': int(round(total)),
            'orders_per_store_night': round(orders / (sum(stores_by_city.values()) * 28), 2),
            'active_night_stores': int(sum(stores_by_city.values()))}
def _scenario_range(order_scale_central, order_scale_low, fee25, stores_by_city,
                    retain_central, retain_low):
    # margin range: forecast interval (low/high city orders) x assumption range.
    # Recompute with city orders swapped to their low/high interval ends.
    def run(which, scale, retain):
        orders = var_total = 0.0
        for cf in city_forecast:
            o = cf[which] * scale
            if cf['city'] in SHRINK_CITIES:
                o *= retain
            var = cf['variable_per_order'] + ((25.0 - cf['avg_fee']) if fee25 else 0.0)
            orders += o; var_total += o * var
        total = var_total - sum(stores_by_city.values()) * 28 * STORE_NIGHT_COST
        return total / orders, total
    lo_m, lo_t = run('next_4wk_low', order_scale_low, retain_low)
    hi_m, hi_t = run('next_4wk_high', order_scale_central, retain_central)
    return r2(lo_m), r2(hi_m), int(round(lo_t)), int(round(hi_t))
stores_now = {c: 4 for c in city_order}
stores_shrunk = {c: (2 if c in SHRINK_CITIES else 4) for c in city_order}
scenario_defs = [
    ('A. Do nothing (16 stores, fee mix as today)', 1.0, 1.0, False, stores_now, 1.0, 1.0,
     'Demand follows my city forecast; fee mix, basket and costs as since launch.'),
    ('B. ₹25 night fee for everyone (16 stores)', fee_factor_central, fee_factor_cautious,
     True, stores_now, 1.0, 1.0,
     'Volume falls %.1f%% (central, from last-4-week experiment rates; cautious bound %.1f%% '
     'from the full experiment). Basket/rider cost unchanged, as AOV did not move in the experiment.'
     % ((1 - fee_factor_central) * 100, (1 - fee_factor_cautious) * 100)),
    ('C. Shrink Hyderabad + Gurugram to 2 night stores each (12 stores)', 1.0, 1.0,
     False, stores_shrunk, RETAIN_CENTRAL, RETAIN_LOW,
     'I assume 85% of Hyderabad/Gurugram night demand is kept by the remaining '
     'stores (range 70–100%); fee mix unchanged.'),
    ('D. B + C combined — my recommendation', fee_factor_central, fee_factor_cautious,
     True, stores_shrunk, RETAIN_CENTRAL, RETAIN_LOW,
     '₹25 fee plus shrink, same assumptions as B and C combined.'),
]
scenarios = []
for name, scale_c, scale_lo, fee25, stores_b, retain_c, retain_lo, assumption in scenario_defs:
    s = _scenario(name, scale_c, fee25, stores_b, retain_c)
    lo_m, hi_m, lo_t, hi_t = _scenario_range(scale_c, scale_lo, fee25, stores_b, retain_c, retain_lo)
    s.update({'margin_range_low': lo_m, 'margin_range_high': hi_m,
              'total_range_low': lo_t, 'total_range_high': hi_t, 'assumption': assumption})
    scenarios.append(s)
prediction = {
    'city_forecast': city_forecast, 'scenarios': scenarios,
    'fee_demand_factor_central': round(fee_factor_central, 4),
    'fee_demand_factor_cautious': round(fee_factor_cautious, 4),
    'shrink_retention_central': RETAIN_CENTRAL,
    'method': 'Each city: 4 candidate methods (trend+day-of-week, last-week naive, '
              '2-week day-of-week mean, ensemble) chosen by rolling-origin backtest '
              '(train 4w/6w, predict next 2w, scored on weekly totals). City forecasts '
              'are scaled to add up to my national forecast. Ranges are 80% intervals '
              'from backtest-style residual resampling, widened by the scenario '
              'assumption ranges. This is a prediction with stated assumptions, not a promise.',
    'headline': 'Next 4 weeks, doing nothing loses about %s per night order. '
                'Fee alone and shrink alone improve it but stay negative; only the '
                'combined move (₹25 fee + shrink Hyderabad/Gurugram) is predicted to '
                'cross zero.' % inr(-scenarios[0]['margin_per_order']),
}

# ---------- dashboard filter cells (all filter combinations) ----------
# One row per city x hour-band x week x group combination, including 'all'
# roll-ups (945 rows), so the dashboard never sums across cells: distinct
# customers and repeat customers are exact for every selectable slice, and
# night-store cost is allocated over the selected city/week scope.
import itertools
sl2 = sl.copy()
sl2['week_str'] = sl2.week_start.dt.strftime('%Y-%m-%d')
DIMS = [('city', 'city'), ('hour_band', 'hour_band'), ('week_start', 'week_str'),
        ('group', 'experiment_group')]
dim_values = {k: sorted(sl2[col].unique()) for k, col in DIMS}
# night orders per city/week scope (all groups) for store-cost sharing
scope_night = {}
for city_v in ['all'] + dim_values['city']:
    for wk_v in ['all'] + dim_values['week_start']:
        m = sl2.night.copy()
        if city_v != 'all': m &= sl2.city == city_v
        if wk_v != 'all': m &= sl2.week_str == wk_v
        scope_night[(city_v, wk_v)] = int(m.sum())
cells = []
for mask in range(16):
    active = [DIMS[i] for i in range(4) if mask & (1 << i)]
    cols = [c for _, c in active]
    if cols:
        grp = sl2.groupby(cols)
        agg = grp.agg(orders=('order_id', 'count'), gmv=('gmv', 'sum'),
                      refund_gmv=('refund_abs', 'sum'),
                      variable_total=('variable_contribution', 'sum'),
                      ontime_orders=('on_time', 'sum'), night_orders=('night', 'sum'))
        night_grp = sl2[sl2.night].groupby(cols).agg(
            night_gmv=('gmv', 'sum'), night_refund_gmv=('refund_abs', 'sum'),
            night_ontime_orders=('on_time', 'sum'),
            night_variable_total=('variable_contribution', 'sum'))
        cust_counts = sl2.groupby(cols + ['customer_id']).size().rename('c').reset_index()
        cust_agg = cust_counts.groupby(cols).agg(customers=('customer_id', 'count'),
                                                 repeat_customers=('c', lambda x: int((x >= 2).sum())))
        agg = agg.join(night_grp).join(cust_agg).fillna(0)
        records = agg.reset_index().to_dict('records')
    else:
        ng = sl2[sl2.night]
        cust = sl2.groupby('customer_id').size()
        records = [{'orders': len(sl2), 'gmv': sl2.gmv.sum(), 'refund_gmv': sl2.refund_abs.sum(),
                    'variable_total': sl2.variable_contribution.sum(),
                    'ontime_orders': int(sl2.on_time.sum()), 'night_orders': int(sl2.night.sum()),
                    'night_gmv': ng.gmv.sum(), 'night_refund_gmv': ng.refund_abs.sum(),
                    'night_ontime_orders': int(ng.on_time.sum()),
                    'night_variable_total': ng.variable_contribution.sum(),
                    'customers': len(cust), 'repeat_customers': int((cust >= 2).sum())}]
    for rec in records:
        sel = {k: 'all' for k, _ in DIMS}
        for k, col in active: sel[k] = str(rec[col])
        # night-store cost for this scope
        if sel['hour_band'] not in ('all', '00\u201304 Night'):
            store_cost = 0.0
        else:
            n_stores = 4 if sel['city'] != 'all' else len(night_stores)
            n_n = 7 if sel['week_start'] != 'all' else n_nights
            scope_cost = n_stores * n_n * STORE_NIGHT_COST
            denom = scope_night[(sel['city'], sel['week_start'])]
            share = (rec['night_orders'] / denom) if denom else 0.0
            store_cost = scope_cost * share
        cells.append({**sel, 'orders': int(rec['orders']), 'gmv': r2(rec['gmv']),
                      'net_gmv': r2(rec['gmv'] - rec['refund_gmv']),
                      'margin_total': r2(rec['variable_total'] - store_cost),
                      'night_margin_total': r2(rec['night_variable_total'] - store_cost),
                      'ontime_orders': int(rec['ontime_orders']),
                      'refund_gmv': r2(rec['refund_gmv']),
                      'customers': int(rec['customers']),
                      'repeat_customers': int(rec['repeat_customers']),
                      'night_orders': int(rec['night_orders']),
                      'night_gmv': r2(rec['night_gmv']),
                      'night_net_gmv': r2(rec['night_gmv'] - rec['night_refund_gmv']),
                      'night_refund_gmv': r2(rec['night_refund_gmv']),
                      'night_ontime_orders': int(rec['night_ontime_orders'])})

kpis = {'night_orders': int(len(night)), 'day_orders': int(len(day)),
        'night_share_pct': answers['q3_night_share_pct'], 'night_aov': answers['q4_aov']['night'],
        'day_aov': answers['q4_aov']['day'],
        'night_margin_per_order': answers['q6_margin_per_order']['night']['brief'],
        'day_margin_per_order': answers['q6_margin_per_order']['day']['brief'],
        'night_margin_refund_adj': answers['q6_margin_per_order']['night']['refund_adjusted'],
        'night_ontime_pct': answers['q5_ontime_pct']['night'], 'day_ontime_pct': answers['q5_ontime_pct']['day'],
        'night_refund_rate_pct': answers['q9_refund_rate_pct']['night'],
        'day_refund_rate_pct': answers['q9_refund_rate_pct']['day'],
        'night_repeat_rate_pct': answers['q8_night_repeat']['repeat_rate_pct'],
        'net_gmv_total': r2(sl.gmv.sum() - sl.refund_abs.sum()),
        'night_contribution_total': r2(night.contribution.sum()),
        'day_contribution_total': r2(day.contribution.sum())}

results = {'answers': answers, 'dq': dq, 'bridge': bridge, 'kpis': kpis, 'city': city_rows,
           'hour_band': band_rows, 'weekly': weekly, 'experiment': experiment, 'halo': halo,
           'forecast': forecast_block, 'breakeven': breakeven, 'sensitivity': sensitivity,
           'robustness': robustness, 'prediction': prediction,
           'margin_waterfall': {'night': waterfall(night, alloc_per_night_order), 'day': waterfall(day, 0.0)},
           'simulator_defaults': {'night_orders': int(len(night)),
                                  'night_orders_per_store_night': round(actual_op_sn, 4),
                                  'avg_gmv': r2(night.gmv.mean()), 'avg_discount': r2(night.discount.mean()),
                                  'delivery_fee': r2(night.delivery_fee.mean()),
                                  'rider_cost': r2(night.rider_cost.mean()), 'packaging': PACK,
                                  'store_cost': STORE_NIGHT_COST, 'active_stores': int(len(night_stores)),
                                  'nights': n_nights, 'gm_rate': GM_RATE, 'repeat_rate': answers['q8_night_repeat']['repeat_rate_pct']},
           'meta': {'launch_date': '2026-09-28', 'nights': n_nights,
                    'period': '3 Aug – 22 Nov 2026 (16 weeks); night since 28 Sep 2026 (8 weeks, 56 nights)'}}

# ---------- SQL cross-check (SQLite) ----------
con = sqlite3.connect(':memory:')
sql_del = delivered[['order_id', 'customer_id', 'city', 'ist', 'hour', 'night', 'since_launch',
                     'gmv', 'discount', 'delivery_fee', 'refund_abs', 'rider_cost', 'on_time',
                     'experiment_group']].copy()
sql_del['ist'] = sql_del.ist.astype(str)
sql_del.to_sql('delivered', con, index=False)
assign.to_sql('assigned', con, index=False)
pd.DataFrame({'raw_rows': [raw_n], 'utc_rows': [utc_rows], 'duplicates_removed': [dup_removed]}).to_sql('raw_stats', con, index=False)
pd.DataFrame({'store_night_total': [store_night_total]}).to_sql('costs', con, index=False)
queries = {
 'q1': "SELECT COUNT(*) FROM delivered",
 'q2': "SELECT city, ROUND(SUM(gmv-refund_abs),2) FROM delivered WHERE since_launch=1 GROUP BY city ORDER BY 2 DESC",
 'q3': "SELECT ROUND(100.0*SUM(night)/COUNT(*),2) FROM delivered WHERE since_launch=1",
 'q4': "SELECT night, ROUND(AVG(gmv),2) FROM delivered WHERE since_launch=1 GROUP BY night ORDER BY night",
 'q5': "SELECT night, ROUND(100.0*AVG(on_time),2) FROM delivered WHERE since_launch=1 GROUP BY night ORDER BY night",
 'q6': """SELECT night, ROUND(AVG(0.22*(gmv-discount)+delivery_fee-rider_cost-7.0)
          - CASE WHEN night=1 THEN (SELECT store_night_total FROM costs)/SUM(night) ELSE 0 END,2)
          FROM delivered WHERE since_launch=1 GROUP BY night ORDER BY night""",
 'q8': """SELECT COUNT(*), SUM(c>=2), ROUND(100.0*AVG(c>=2),2) FROM
          (SELECT customer_id, COUNT(*) c FROM delivered WHERE since_launch=1 AND night=1 GROUP BY customer_id)""",
 'q9': "SELECT night, ROUND(100.0*SUM(refund_abs)/SUM(gmv),2) FROM delivered WHERE since_launch=1 GROUP BY night ORDER BY night",
 'q10': "SELECT duplicates_removed FROM raw_stats",
 'q11': "SELECT utc_rows FROM raw_stats",
 'q12': """SELECT a.experiment_group, ROUND(1.0*COUNT(d.order_id)/COUNT(DISTINCT a.customer_id),4)
           FROM assigned a LEFT JOIN delivered d ON d.customer_id=a.customer_id
             AND d.since_launch=1 AND d.night=1 GROUP BY a.experiment_group""",
}
sql_out = {k: con.execute(v).fetchall() for k, v in queries.items()}
results['sql_crosscheck'] = {k: [list(map(str, row)) for row in v] for k, v in sql_out.items()}
results['sql_queries'] = queries

(OUT / 'results.json').write_text(json.dumps(results, indent=1))
pd.DataFrame(cells).to_csv(OUT / 'filter_cells.csv', index=False)
pd.DataFrame(city_rows).to_csv(OUT / 'city_economics.csv', index=False)
pd.DataFrame(band_rows).to_csv(OUT / 'hour_band_economics.csv', index=False)
pd.DataFrame(weekly).to_csv(OUT / 'weekly.csv', index=False)
pd.DataFrame(exp_weekly).to_csv(OUT / 'experiment_weekly.csv', index=False)
pd.DataFrame(store_rows).to_csv(OUT / 'store_ranking.csv', index=False)
pd.DataFrame(tornado).to_csv(OUT / 'sensitivity_tornado.csv', index=False)
pd.DataFrame([{k: v for k, v in cf.items() if k not in ('weekly', 'backtest_all_models')}
              for cf in city_forecast]).to_csv(OUT / 'city_forecast.csv', index=False)
pd.DataFrame(scenarios).to_csv(OUT / 'scenario_prediction.csv', index=False)
# dashboard data
answers_table = [
 {'n': 1, 'question': 'Delivered orders after cleaning (16 weeks)', 'answer': f"{answers['q1_delivered_clean']:,}", 'detail': 'Deduped by order_id, test orders excluded. SQL: sql/answers.sql Q1'},
 {'n': 2, 'question': 'Net GMV by city since launch (ranked)', 'answer': ' · '.join(f"{k} ₹{v:,.0f}" for k, v in answers['q2_net_gmv_by_city'].items()), 'detail': 'GMV minus refunds attributed to original order. Q2'},
 {'n': 3, 'question': 'Night share of orders since launch', 'answer': f"{answers['q3_night_share_pct']}%", 'detail': f"{kpis['night_orders']:,} of {kpis['night_orders']+kpis['day_orders']:,} orders. Q3"},
 {'n': 4, 'question': 'AOV night vs day since launch', 'answer': f"Night ₹{answers['q4_aov']['night']} · Day ₹{answers['q4_aov']['day']}", 'detail': 'Mean GMV per delivered order. Q4'},
 {'n': 5, 'question': 'On-time % night vs day since launch', 'answer': f"Night {answers['q5_ontime_pct']['night']}% · Day {answers['q5_ontime_pct']['day']}%", 'detail': 'Delivered within promised minutes. Q5'},
 {'n': 6, 'question': 'Contribution margin/order night vs day', 'answer': f"Night {inr(answers['q6_margin_per_order']['night']['brief'])} · Day {inr(answers['q6_margin_per_order']['day']['brief'])}", 'detail': '22%*(GMV-discount)+fee-rider-packaging-night store. Refund-adjusted night: ' + inr(answers['q6_margin_per_order']['night']['refund_adjusted']) + '. Q6'},
 {'n': 7, 'question': 'Most negative margin city (night)', 'answer': f"{answers['q7_worst_city']['city']} {inr(answers['q7_worst_city']['margin_per_night_order'])}/order", 'detail': 'Store cost allocated within city. Q7'},
 {'n': 8, 'question': 'Night repeat rate', 'answer': f"{answers['q8_night_repeat']['repeat_rate_pct']}%", 'detail': f"{answers['q8_night_repeat']['repeat_customers']:,} of {answers['q8_night_repeat']['customers']:,} night customers ordered 2+ times. Q8"},
 {'n': 9, 'question': 'Refund rate night vs day', 'answer': f"Night {answers['q9_refund_rate_pct']['night']}% · Day {answers['q9_refund_rate_pct']['day']}%", 'detail': 'Refunded GMV / GMV, attributed to original order band. Q9'},
 {'n': 10, 'question': 'Duplicate order rows removed', 'answer': f"{answers['q10_duplicates_removed']:,}", 'detail': 'Same order_id across app/legacy POS. Q10'},
 {'n': 11, 'question': 'Raw rows with UTC timestamps', 'answer': f"{answers['q11_utc_rows']:,}", 'detail': 'legacy_pos Z-suffix rows, converted to IST. Q11'},
 {'n': 12, 'question': 'Experiment: night orders/assigned user + lift', 'answer': f"Free {answers['q12_experiment']['free_delivery_per_user']} · Control {answers['q12_experiment']['control_per_user']} · Lift +{answers['q12_experiment']['lift_pct']}%", 'detail': 'ITT, all assigned users incl. zero orders. Q12'},
]
results['answers_table'] = answers_table
dash = {'meta': {**results['meta'], 'title': 'Zippto Night Owl',
                 'decision': 'Keep night delivery only where it can pay: end blanket free delivery, charge a night fee / minimum basket, and shrink Hyderabad & Gurugram night stores first. Night loses ₹21.52/order today; Bengaluru is near break-even.',
                 'subtitle': 'Are late-night orders making or losing money?'},
        'kpis': kpis, 'answers': answers_table, 'answers_raw': answers, 'dq': dq, 'bridge': bridge, 'city': city_rows,
        'hour_band': band_rows, 'weekly': weekly, 'experiment': experiment,
        'margin_waterfall': results['margin_waterfall'],
        'simulator_defaults': results['simulator_defaults'],
        'forecast': forecast_block['series'], 'forecast_meta': forecast_block,
        'halo': halo, 'breakeven': breakeven, 'robustness': robustness,
        'prediction': prediction, 'filters_data': cells}
(ROOT / 'docs' / 'data.json').write_text(json.dumps(dash))
(OUT / 'results.json').write_text(json.dumps(results, indent=1))
print(json.dumps({'answers': answers, 'bridge': bridge, 'breakeven': breakeven,
                  'exp_groups': exp_groups, 'lift_ci': [experiment['lift_ci_low_pct'], experiment['lift_ci_high_pct']],
                  'p': experiment['p_value'], 'balance': balance, 'halo': halo['rows'],
                  'forecast': forecast, 'backtest': forecast_block['backtest'],
                  'trend_pct_per_week': forecast_block['trend_pct_per_week'],
                  'sql': results['sql_crosscheck']}, indent=1))
