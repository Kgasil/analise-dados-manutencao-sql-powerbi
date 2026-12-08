"""Reproducible synthetic maintenance case; no third-party packages or real data."""
import argparse
import csv
import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

SEED = 20261208
KINDS = ('Corretiva', 'Preventiva', 'Preditiva')


def generate():
    rng = random.Random(SEED)
    assets = [(f'EQ-{i:03}', f'Linha {1 + (i-1)//6}', ('Alta', 'Media', 'Baixa')[i%3])
              for i in range(1, 25)]
    raw = []
    for i in range(1, 1201):
        code, _, _ = rng.choice(assets)
        kind = rng.choices(KINDS, weights=(4, 5, 1))[0]
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        # Introduce a synthetic concentration on one asset to exercise analysis.
        minutes = rng.randint(30, 480) if kind == 'Corretiva' else rng.randint(10, 120)
        if code == 'EQ-001' and kind == 'Corretiva':
            minutes *= 2
        raw.append((f'OS-{i:05}', code, day.isoformat(), kind, minutes, rng.randint(5000, 150000)))
    raw += raw[:20]  # identical replays
    raw += [('BAD-1', 'EQ-001', '2025-02-01', 'Corretiva', -10, 100),
            ('BAD-2', 'EQ-999', '2025-02-01', 'Corretiva', 10, 100),
            ('BAD-3', 'EQ-001', 'invalid', 'Corretiva', 10, 100)]
    return assets, raw


def clean(assets, raw):
    codes = {a[0] for a in assets}
    accepted, rejected, seen = [], [], {}
    for row in raw:
        ident, code, day, kind, minutes, cents = row
        reason = None
        try:
            date.fromisoformat(day)
        except ValueError:
            reason = 'invalid_date'
        if not ident or code not in codes or kind not in KINDS or minutes < 0 or cents < 0:
            reason = 'invalid_fields'
        if reason is None and ident in seen:
            reason = 'duplicate' if seen[ident] == row else 'conflicting_id'
        if reason:
            rejected.append((*row, reason))
        else:
            accepted.append(row)
            seen[ident] = row
    return accepted, rejected


def write_csv(path, header, rows):
    with path.open('w', encoding='utf-8', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(header)
        writer.writerows(rows)


ASSET_FIELDS = ('asset_id', 'production_line', 'criticality')
ORDER_FIELDS = ('order_id', 'asset_id', 'date', 'maintenance_type', 'downtime_minutes', 'parts_cost_cents')


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    assets, raw = generate()
    orders, rejects = clean(assets, raw)
    write_csv(output / 'assets.csv', ASSET_FIELDS, assets)
    write_csv(output / 'orders_raw.csv', ORDER_FIELDS, raw)
    write_csv(output / 'orders.csv', ORDER_FIELDS, orders)
    write_csv(output / 'rejected.csv', (*ORDER_FIELDS, 'reason'), rejects)
    with sqlite3.connect(':memory:') as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('CREATE TABLE assets(asset_id TEXT PRIMARY KEY, production_line TEXT, criticality TEXT)')
        db.execute('CREATE TABLE orders(order_id TEXT PRIMARY KEY, asset_id TEXT REFERENCES assets(asset_id), date TEXT, maintenance_type TEXT, downtime_minutes INTEGER CHECK(downtime_minutes>=0), parts_cost_cents INTEGER CHECK(parts_cost_cents>=0))')
        db.executemany('INSERT INTO assets VALUES(?,?,?)', assets)
        db.executemany('INSERT INTO orders VALUES(?,?,?,?,?,?)', orders)
        cursor = db.execute('''SELECT a.asset_id, a.production_line, COUNT(o.order_id) AS orders,
            SUM(o.downtime_minutes) AS downtime_minutes, SUM(o.parts_cost_cents) AS parts_cost_cents,
            SUM(CASE WHEN o.maintenance_type='Corretiva' THEN 1 ELSE 0 END) AS corrective_orders,
            AVG(CASE WHEN o.maintenance_type='Corretiva' THEN o.downtime_minutes END) AS mttr_proxy_minutes
            FROM assets a LEFT JOIN orders o USING(asset_id)
            GROUP BY a.asset_id, a.production_line ORDER BY downtime_minutes DESC, a.asset_id''')
        header = [col[0] for col in cursor.description]
        summary = cursor.fetchall()
    write_csv(output / 'asset_kpis.csv', header, summary)
    assert len(raw) == len(orders) + len(rejects)
    assert len(orders) == len({row[0] for row in orders})
    assert sum(row[3] for row in summary) == sum(row[4] for row in orders)
    assert sum(row[4] for row in summary) == sum(row[5] for row in orders)
    result = {'assets': len(assets), 'raw': len(raw), 'accepted': len(orders), 'rejected': len(rejects),
              'downtime_minutes': sum(row[4] for row in orders), 'parts_cost_cents': sum(row[5] for row in orders)}
    write_csv(output / 'quality_summary.csv', ('metric', 'value'), result.items())
    return result, Counter(row[-1] for row in rejects), summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('output'))
    args = parser.parse_args()
    print(run(args.output))
