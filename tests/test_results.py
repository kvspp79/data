"""Sanity/reconciliation checks on pipeline outputs + dashboard data."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / 'outputs' / 'results.json').read_text())
D = json.loads((ROOT / 'docs' / 'data.json').read_text())
b = R['bridge']
assert b['raw_rows'] == b['clean_delivered'] + b['duplicates_removed'] + b['test_orders_removed'] \
    + b['cancelled_removed'] + b['refund_rows_separated'], b
cells = D['filters_data']
assert len(cells) == 945, len(cells)  # every city x band x week x group combo incl. 'all'
def cell(city='all', band='all', week='all', group='all'):
    hits = [c for c in cells if c['city'] == city and c['hour_band'] == band
            and c['week_start'] == week and c['group'] == group]
    assert len(hits) == 1, (city, band, week, group, len(hits))
    return hits[0]
total = cell()
assert total['orders'] == R['kpis']['night_orders'] + R['kpis']['day_orders']
assert total['night_orders'] == R['kpis']['night_orders']
assert abs(total['net_gmv'] - R['kpis']['net_gmv_total']) < 1.0
assert abs(total['margin_total']
           - (R['kpis']['night_contribution_total'] + R['kpis']['day_contribution_total'])) < 1.0
night_cell = cell(band='00\u201304 Night')
assert night_cell['orders'] == R['kpis']['night_orders']
assert night_cell['customers'] == R['answers']['q8_night_repeat']['customers']
assert night_cell['repeat_customers'] == R['answers']['q8_night_repeat']['repeat_customers']
assert abs(night_cell['margin_total'] / night_cell['orders']
           - R['kpis']['night_margin_per_order']) < 0.01
# finest cells (no roll-up) partition the total exactly
finest = [c for c in cells if 'all' not in (c['city'], c['hour_band'], c['week_start'], c['group'])]
assert sum(c['orders'] for c in finest) == total['orders']
# a weekly night slice carries that week's full store cost
wk1 = cell(band='00\u201304 Night', week=R['weekly'][0]['week_start'])
assert abs(wk1['margin_total'] / wk1['orders'] - R['weekly'][0]['night_margin_per_order']) < 0.05, wk1
assert sum(c['orders'] for c in R['city']) == R['kpis']['night_orders'] + R['kpis']['day_orders']
assert sum(w['night_orders'] for w in R['weekly']) == R['kpis']['night_orders']
assert len(R['answers_table']) == 12 and len(D['answers']) == 12
g = {x['group']: x for x in R['experiment']['groups']}
assert g['free_delivery']['assigned_users'] + g['control']['assigned_users'] == 42000
assert R['breakeven']['n_nights'] == 56 and R['breakeven']['night_enabled_stores'] == 16
assert abs(R['breakeven']['store_cost_total'] - 16 * 56 * 2300) < 0.01
# simulator must use the exact night-order total, not rounded orders/store-night x stores x nights
assert D['simulator_defaults']['night_orders'] == R['kpis']['night_orders'] == 29343
print('Result reconciliations: ALL PASS')
