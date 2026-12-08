"""Synthetic maintenance ETL, SQLite analytics and BI-ready CSVs. No dependencies."""
import csv
import json
import random
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


def run(output=Path('saida'), seed=42):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    assets = [(f'EQ-{i:03}', f'Linha {(i-1)//8+1}', ['Alta','Media','Baixa'][i%3]) for i in range(1,49)]
    start = date(2025,1,1)
    calendar = [((start+timedelta(days=i)).isoformat(), (start+timedelta(days=i)).strftime('%Y-%m')) for i in range(365)]
    raw = []
    for i in range(1,1201):
        asset = rng.choice(assets)[0]
        day = rng.choice(calendar)[0]
        kind = rng.choices(['Corretiva','Preventiva','Preditiva'], [45,40,15])[0]
        raw.append((i, ' '+asset.lower()+' ', day, kind, rng.randint(2,48)/4, rng.randint(1000,800000)))
    raw += raw[:60] + [(1201,'EQ-001',calendar[0][0],'Corretiva',-1,100),(1202,'EQ-999',calendar[0][0],'Preventiva',2,100)]
    valid, rejected, duplicates, seen = [], [], 0, set()
    codes, dates = {a[0] for a in assets}, {d[0] for d in calendar}
    for i, code, day, kind, hours, cents in raw:
        code = code.strip().upper()
        if code not in codes or day not in dates or hours < 0 or cents < 0:
            rejected.append((i,code,'invalid asset, date or value'))
            continue
        if i in seen:
            duplicates += 1
            continue
        seen.add(i)
        valid.append((i,code,day,kind,hours,cents))
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript('''PRAGMA foreign_keys=ON;
        CREATE TABLE ativos(codigo TEXT PRIMARY KEY, linha TEXT, criticidade TEXT);
        CREATE TABLE calendario(data TEXT PRIMARY KEY, mes TEXT);
        CREATE TABLE ordens(id INTEGER PRIMARY KEY, codigo TEXT REFERENCES ativos(codigo), data TEXT REFERENCES calendario(data), tipo TEXT, horas REAL CHECK(horas>=0), custo_centavos INTEGER CHECK(custo_centavos>=0));''')
        db.executemany('INSERT INTO ativos VALUES (?,?,?)', assets)
        db.executemany('INSERT INTO calendario VALUES (?,?)', calendar)
        db.executemany('INSERT INTO ordens VALUES (?,?,?,?,?,?)', valid)
        def export(name, query):
            cur = db.execute(query)
            with (output/name).open('w', newline='', encoding='utf-8') as fp:
                w = csv.writer(fp)
                w.writerow([col[0] for col in cur.description])
                w.writerows(cur)
        export('ativos.csv','SELECT * FROM ativos ORDER BY codigo')
        export('calendario.csv','SELECT * FROM calendario ORDER BY data')
        export('ordens.csv','SELECT * FROM ordens ORDER BY id')
        export('kpi_mensal.csv', '''SELECT c.mes, a.linha, COUNT(*) AS ordens, SUM(o.horas) AS downtime_h, SUM(o.custo_centavos) AS custo_centavos, SUM(CASE WHEN o.tipo='Corretiva' THEN 1 ELSE 0 END) AS corretivas, AVG(CASE WHEN o.tipo='Corretiva' THEN o.horas END) AS mttr_proxy_h FROM ordens o JOIN ativos a USING(codigo) JOIN calendario c USING(data) GROUP BY c.mes,a.linha ORDER BY c.mes,a.linha''')
        count, hours, cents = db.execute('SELECT COUNT(*),SUM(horas),SUM(custo_centavos) FROM ordens').fetchone()
    with (output/'rejeitados.csv').open('w',newline='',encoding='utf-8') as fp:
        w=csv.writer(fp); w.writerow(['id','codigo','motivo']); w.writerows(rejected)
    audit = dict(seed=seed, raw=len(raw), accepted=count, duplicates=duplicates, rejected=len(rejected), assets=len(assets), days=len(calendar), downtime_h=hours, cost_cents=cents)
    assert audit['raw'] == count + duplicates + len(rejected)
    (output/'auditoria.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    return audit


if __name__ == '__main__':
    print(json.dumps(run(),indent=2))
