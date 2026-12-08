import csv
import tempfile
import unittest
from pathlib import Path
from pipeline_manutencao import run

class PipelineTest(unittest.TestCase):
    def test_reconciliation_and_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp); audit=run(out)
            self.assertEqual((audit['raw'],audit['accepted'],audit['duplicates'],audit['rejected']), (1262,1200,60,2))
            def rows(name):
                with (out/name).open(encoding='utf-8',newline='') as fp: return list(csv.DictReader(fp))
            orders=rows('ordens.csv'); assets=rows('ativos.csv'); dates=rows('calendario.csv'); kpis=rows('kpi_mensal.csv')
            self.assertEqual(len({r['id'] for r in orders}),1200)
            self.assertTrue({r['codigo'] for r in orders} <= {r['codigo'] for r in assets})
            self.assertTrue({r['data'] for r in orders} <= {r['data'] for r in dates})
            self.assertEqual(sum(int(r['ordens']) for r in kpis),1200)
            self.assertEqual(sum(int(r['custo_centavos']) for r in kpis),audit['cost_cents'])
            self.assertAlmostEqual(sum(float(r['downtime_h']) for r in kpis),audit['downtime_h'])
            self.assertEqual(len(rows('rejeitados.csv')),2)
    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertEqual(run(Path(a)),run(Path(b)))
            for file in Path(a).iterdir(): self.assertEqual(file.read_bytes(),(Path(b)/file.name).read_bytes())

if __name__=='__main__': unittest.main()
