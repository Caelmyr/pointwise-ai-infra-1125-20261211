from contextlib import redirect_stdout
from io import StringIO
import json
from threading import Thread
from urllib.request import Request,urlopen
from relieflab.__main__ import main
from relieflab.drill.fixtures import EDITION,product
from relieflab.http import make_server
from tests.support import BenchCase


class TestDrill(BenchCase):
    def test_demo_keeps_tape_identity_and_actual_depths(self):
        result = self.drill.demo()
        self.assertEqual(result['tape']['tape'],result['delivery']['tape'])
        self.assertEqual(result['delivery']['actual'],['3','4','2'])
        self.assertEqual(result['delivery']['after']['pos'],3)

    def test_fragment_arrival_does_not_change_seal(self):
        result = self.drill.reorder()
        self.assertTrue(result['same_evidence'])
        self.assertTrue(result['same_model'])
        self.assertEqual(result['memory'],'1/2')

    def test_fault_replay_is_durable_after_success(self):
        result = self.drill.fault()
        self.assertEqual(result['held']['state'],'cursor-hold')
        self.assertEqual(result['good']['state'],'pressed')
        self.assertTrue(result['same_replay'])
        self.assertEqual(result['positions'],3)

    def test_segmented_edition_counts_actual_contacts(self):
        result = self.drill.segment_demo()
        self.assertEqual(result['first']['actual']+result['second']['actual'],['3','4','2','3'])
        self.assertTrue(result['same_tape'])
        self.assertEqual(result['journal']['physical_contacts'],4)
        self.assertEqual(result['journal']['off_spec'],0)
        self.assertEqual(result['journal']['remaining'],0)

    def test_workstation_reads_calibration_and_actual_card(self):
        result = self.drill.workstation()
        self.assertTrue(result['current_calibration'])
        self.assertTrue(result['export_verified'])
        self.assertEqual(result['drive_diagnostics']['preserved']['peak'],'7/2')

    def test_bench_really_produces_all_requested_marks(self):
        result = self.drill.bench(9)
        self.assertEqual(result['marks'],9)
        self.assertEqual(result['batches'],5)
        self.assertEqual(self.drill.bed.totals(EDITION)['remaining'],0)
        self.assertGreater(result['peak_traced_bytes'],0)
        self.assertGreaterEqual(result['p95_ms'],result['p50_ms'])

    def test_live_http_routes_drive_and_read_same_receipt(self):
        self.drill.prepare()
        with make_server(self.drill.station,'127.0.0.1',0) as server:
            thread = Thread(target=lambda: server.serve_forever(poll_interval=.01))
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'
            def read(path, data=None):
                request = Request(base+path,data=data)
                with urlopen(request,timeout=2) as response:
                    return json.load(response)
            try:
                self.assertEqual(read('/healthz'),{'status':'ok'})
                self.assertIn('POST /press',read('/routes')['routes'])
                receipt = read('/press',json.dumps(product('live')).encode())
                self.assertEqual(receipt['actual'],['3','4','2'])
                self.assertEqual(read(f'/receipt/{EDITION}/live'),receipt)
                self.assertEqual(read(f'/bed/{EDITION}')['pulse'],3)
            finally:
                server.shutdown()
                thread.join()

    def test_cli_reads_the_same_persistent_bed(self):
        self.drill.demo()
        out = StringIO()
        with redirect_stdout(out):
            main(['--home',str(self.drill.station),'bed',EDITION])
        self.assertEqual(json.loads(out.getvalue())['pos'],3)
