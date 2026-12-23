"""Run cleaning.sql + answers.sql from raw CSVs in SQLite; compare to results.json."""
import json, sqlite3, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
con = sqlite3.connect(':memory:')
for table, fname in [('raw_orders', 'orders.csv'), ('stores', 'stores.csv'),
                     ('experiment_assignment', 'experiment_assignment.csv')]:
    with open(ROOT / 'data' / 'raw' / fname, newline='') as f:
        rows = list(csv.reader(f))
    cols = rows[0]
    con.execute(f"CREATE TABLE {table} ({','.join(c + ' TEXT' for c in cols)})")
    con.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows[1:])
con.executescript((ROOT / 'sql' / 'cleaning.sql').read_text())
sql = (ROOT / 'sql' / 'answers.sql').read_text()
stmts = [s.strip() for s in sql.split(';') if 'SELECT' in s.upper()]
# strip comment lines
clean = []
for s in stmts:
    lines = [l for l in s.splitlines() if not l.strip().startswith('--')]
    q = '\n'.join(lines).strip()
    if q:
        clean.append(q)
out = [con.execute(q).fetchall() for q in clean]
res = json.loads((ROOT / 'outputs' / 'results.json').read_text())
a = res['answers']
assert out[0][0][0] == a['q1_delivered_clean'], out[0]
assert out[1][0][0] == 'Bengaluru' and abs(out[1][0][1] - a['q2_net_gmv_by_city']['Bengaluru']) < 0.01
assert abs(out[2][0][0] - a['q3_night_share_pct']) < 0.01
assert abs(out[3][1][1] - a['q4_aov']['night']) < 0.01 and abs(out[3][0][1] - a['q4_aov']['day']) < 0.01
assert abs(out[4][1][1] - a['q5_ontime_pct']['night']) < 0.01
assert abs(out[5][1][1] - a['q6_margin_per_order']['night']['brief']) < 0.01, out[5]
assert abs(out[5][0][1] - a['q6_margin_per_order']['day']['brief']) < 0.01
assert out[6][0][0] == a['q7_worst_city']['city'], out[6]
assert abs(out[6][0][1] - a['q7_worst_city']['margin_per_night_order']) < 0.01
assert out[7][0][0] == a['q8_night_repeat']['customers']
assert abs(out[7][0][2] - a['q8_night_repeat']['repeat_rate_pct']) < 0.01
assert abs(out[8][1][1] - a['q9_refund_rate_pct']['night']) < 0.01
assert out[9][0][0] == a['q10_duplicates_removed']
assert out[10][0][0] == a['q11_utc_rows']
q12 = {r[0]: r[1] for r in out[11]}
q12_lift = {r[0]: r[2] for r in out[11]}
assert abs(q12['free_delivery'] - a['q12_experiment']['free_delivery_per_user']) < 0.0001
assert abs(q12['control'] - a['q12_experiment']['control_per_user']) < 0.0001
assert abs(q12_lift['free_delivery'] - a['q12_experiment']['lift_pct']) < 0.01, q12_lift
print('SQL standalone cross-check: ALL 12 MATCH Python pipeline')
for i, o in enumerate(out, 1):
    print(f'Q{i}:', o)
