"""Validate work equivalence and integrity of the actual benchmark artifacts."""
import unittest,asyncio,json
from pathlib import Path
from urllib.parse import urlsplit
from apps import cpu_intensive_task,payload
from benchmark import parse_ab
HERE=Path(__file__).resolve().parent

class ExperimentTests(unittest.TestCase):
    def test_work_matches_closed_form_sum(self):
        self.assertEqual(cpu_intensive_task(),10_000_000*(10_000_000-1)//2)

    def test_async_offload_keeps_computation(self):
        async def check():
            direct=await payload(False);offloaded=await payload(True)
            self.assertIn('49999995000000',direct['message']);self.assertIn('49999995000000',offloaded['message'])
        asyncio.run(check())

    def test_measured_runs_complete_and_only_loopback(self):
        rows=json.loads((HERE/'results.json').read_text());self.assertEqual(len(rows),36)
        self.assertEqual({r['framework'] for r in rows},{'fastapi','starlette','aiohttp'})
        self.assertEqual(sum(r['completed'] for r in rows),864)
        for row in rows:
            self.assertEqual(row['failed'],0);self.assertEqual(row['non_2xx'],0)
            self.assertEqual(urlsplit(row['command'][-1]).hostname,'127.0.0.1')
            name=f"{row['framework']}-{row['endpoint']}-c{row['concurrency']}-r{row['repeat']}"
            actual=parse_ab((HERE/'raw'/(name+'.txt')).read_text())
            for key,value in actual.items():self.assertEqual(row[key],value)
            raw=(HERE/'raw'/(name+'.tsv')).read_text().splitlines();self.assertEqual(len(raw),25)

    def test_mixed_probes_record_real_statuses(self):
        files=list((HERE/'raw').glob('*-health-probes.json'));self.assertEqual(len(files),6)
        for path in files:
            mixed=parse_ab(path.with_name(path.name.replace('-health-probes.json','-mixed-ab.txt')).read_text())
            self.assertEqual(mixed['completed'],16);self.assertEqual(mixed['failed'],0);self.assertEqual(mixed['non_2xx'],0)
            samples=json.loads(path.read_text());self.assertGreater(len(samples),1)
            self.assertTrue(all(s['status']==200 and s['latency_ms']>0 for s in samples))
if __name__=='__main__':unittest.main(verbosity=2)
