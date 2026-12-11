"""GSB shift regressions: weighted fitting, suspensions, witness interleaving, replay."""
import json
from contextlib import redirect_stdout
from io import StringIO
from threading import Thread
from urllib.request import Request, urlopen

from relieflab.bed.service import Bed
from relieflab.__main__ import main
from relieflab.edition.service import Editions
from relieflab.estimate.moments import fitted_memory, vector
from relieflab.estimate.service import Estimate
from relieflab.http import make_server
from relieflab.readings.service import Readings
from relieflab.shift_rehearsal import (
    PAGE_A, PAGE_B, PAGE_MASK, certificate, product_request, proof_robustness,
    run_shift, witness_request)
from relieflab.store import Stop
from tests.support import BenchCase


def lab_with_task_proofs(root, edition='gsb-proof', depths=(3, 4), pages=(PAGE_A, PAGE_B)):
    readings = Readings(root)
    readings.patterns.create({'edition': edition, 'stock': 'cotton',
                               'depths': list(depths), 'coupons': ['pa', 'pb'], 'limit': 4})
    for page in pages:
        readings.accept(edition, page)
    return readings, Estimate(root)


class TestWeightedFit(BenchCase):
    def test_task_pair_fits_weighted_least_squares_not_unweighted_ratio_mean(self):
        _, model = lab_with_task_proofs(self.root / 'lab')
        fit = model.fit('gsb-proof')
        # Task proofs (2,1,3,2) and (4,1,2,1): WLS cross/squares = 12/24 = 1/2.
        self.assertEqual(fit['memory'], '1/2')
        self.assertEqual(fit['estimator'], 'weighted-least-squares')
        self.assertEqual(fit['joint_statistics']['cross'], '12')
        self.assertEqual(fit['joint_statistics']['incoming_squared'], '24')
        audit = model.coupons.evidence('gsb-proof')
        self.assertEqual(str(fitted_memory(audit['active'])), '1/2')
        # The obsolete unweighted mean of per-coupon ratios would be (1 + 1/4)/2 = 5/8.
        ratios = [(depth - effort) / previous
                  for _, _, previous, effort, depth, _ in map(vector, audit['active'])]
        self.assertEqual(str(sum(ratios) / len(ratios)), '5/8')
        self.assertNotEqual(fit['memory'], '5/8')

    def test_evidence_invariant_to_order_resend_mask_and_fragment_size(self):
        report = proof_robustness(self.root / 'proofs')
        self.assertTrue(report['invariant_evidence_and_coefficient'])
        self.assertEqual(report['wls_coefficient'], '1/2')
        self.assertEqual(report['evidence_digest'],
                         report['variants']['page-order-reversed']['evidence'])
        self.assertEqual(report['evidence_digest'],
                         report['variants']['one-page-both-proofs']['evidence'])
        self.assertEqual(report['evidence_digest'],
                         report['variants']['extra-occluded-rows']['evidence'])
        self.assertEqual(report['identical_page_resend_states'], ['replayed', 'replayed'])

    def test_mask_page_payload_is_ignored_even_with_real_coupon_label(self):
        readings, model = lab_with_task_proofs(
            self.root / 'mask-lab', pages=(PAGE_A, PAGE_B, PAGE_MASK))
        evidence = readings.evidence('gsb-proof')
        self.assertEqual(evidence['active'][0][0], 'pa')
        self.assertEqual(model.fit('gsb-proof')['memory'], '1/2')
        totals = readings.claim_totals('gsb-proof')
        self.assertEqual(totals['masked'], 2)
        self.assertEqual(totals['usable'], 2)

    def test_non_identifiable_coefficient_is_explicitly_pending(self):
        zero_a = dict(PAGE_A, fragment='zero-a', samples=[
            dict(PAGE_A['samples'][0], previous=0)])
        zero_b = dict(PAGE_B, fragment='zero-b', samples=[
            dict(PAGE_B['samples'][0], previous=0)])
        _, model = lab_with_task_proofs(self.root / 'zero-lab',
                                        pages=(zero_a, zero_b))
        with self.assertRaisesRegex(Stop, '待补'):
            model.fit('gsb-proof')
        with self.assertRaisesRegex(Stop, 'no witnessed previous drive'):
            Editions(self.root / 'zero-lab').issue('gsb-proof', 'preserve')
        self.assertEqual(Editions(self.root / 'zero-lab').register()['installed'], [])

    def test_fitted_value_outside_certification_range_refuses_issue(self):
        bad_a = {'fragment': 'bad-a', 'stock': 'cotton', 'samples': [
            {'coupon': 'pa', 'revision': 1, 'previous': 1, 'effort': 0, 'depth': 2,
             'weight': 1, 'visible': True}]}
        bad_b = {'fragment': 'bad-b', 'stock': 'cotton', 'samples': [
            {'coupon': 'pb', 'revision': 1, 'previous': 2, 'effort': 0, 'depth': 4,
             'weight': 1, 'visible': True}]}
        lab = self.root / 'bad-lab'
        readings, model = lab_with_task_proofs(lab, edition='badcoef',
                                               depths=(3, 4), pages=(bad_a, bad_b))
        # WLS = (1*1*2 + 1*2*4) / (1*1 + 1*4) = 2, outside [0,1].
        with self.assertRaisesRegex(Stop, r'outside the\s+instrument certification'):
            model.fit('badcoef')
        with self.assertRaisesRegex(Stop, 'outside'):
            Editions(lab).issue('badcoef', 'preserve')
        self.assertEqual(Editions(lab).due()['pending'], ['badcoef'])

    def test_cli_shift_drill_runs_the_whole_assertive_narrative(self):
        output = StringIO()
        with redirect_stdout(output):
            main(['shift'])
        report = json.loads(output.getvalue())
        self.assertTrue(report['ok'])
        self.assertTrue(report['proof_robustness']['invariant_evidence_and_coefficient'])
        self.assertEqual(report['stages']['part4_resume']['final_status']['pulse'], 5)


class TestSuspensionAndResume(BenchCase):
    def provision_hold(self, home):
        lab = self.root / 'hold-lab'
        readings, _ = lab_with_task_proofs(lab, edition='gsb-hold', depths=(3, 1))
        issuer = Editions(lab)
        issuer.issue('gsb-hold', 'preserve')
        band = lab / 'band.json'
        issuer.export('gsb-hold', band)
        bench = home
        Editions(bench).install(json.loads(band.read_text()))
        bed = Bed(bench)
        bed.mount(certificate('gsb-hold', 0, 0, '1/2'))
        return bed

    def test_infeasible_full_segment_leaves_readable_suspended_receipt_and_state(self):
        bed = self.provision_hold(self.root / 'hold-full')
        request = product_request('gsb-hold', 'hold-full', 0, 2)
        held = bed.press(request)
        self.assertEqual(held['state'], 'suspended')
        self.assertEqual(held['violations'][0]['offset'], 1)
        self.assertEqual(held['violations'][0]['required'], '-1/2')
        self.assertEqual(held['plan']['efforts'], ['3', '-1/2'])
        self.assertEqual(bed.status('gsb-hold'),
                         {'edition': 'gsb-hold', 'pos': 0, 'last': '0', 'product_last': '0',
                          'blanks': 0, 'entered': False, 'pulse': 0})
        # The suspension is a stored business receipt, retrievable cold and idempotent.
        cold = Bed(self.root / 'hold-full')
        self.assertEqual(cold.receipt('gsb-hold', 'hold-full'), held)
        self.assertEqual(cold.press(dict(request)), held)
        self.assertEqual(cold.status('gsb-hold')['pulse'], 0)
        # A new ticket re-checks the unchanged physical state and suspends again.
        again = cold.press(product_request('gsb-hold', 'hold-retry', 0, 2))
        self.assertEqual(again['state'], 'suspended')
        self.assertNotEqual(again['ticket'], held['ticket'])

    def test_same_spec_control_delivers_first_position(self):
        bed = self.provision_hold(self.root / 'hold-first')
        first = bed.press(product_request('gsb-hold', 'hold-first', 0, 1))
        self.assertEqual(first['state'], 'pressed')
        self.assertEqual(first['actual'], ['3'])
        self.assertEqual(first['plan']['efforts'], ['3'])
        self.assertEqual(first['after']['pos'], 1)
        self.assertEqual(first['after']['pulse'], 1)

    def test_witness_between_segments_becomes_the_planning_entry(self):
        report = run_shift(self.root / 'shift')
        stage = report['stages']['part4_resume']
        self.assertEqual(stage['suspended_rest_a']['state'], 'suspended')
        self.assertEqual(stage['suspended_rest_a']['violations'][0]['required'], '-1')
        self.assertEqual(stage['delivered_rest_b']['actual'], ['1', '2'])
        self.assertTrue(stage['cold_replay_all_identical'])
        self.assertEqual(stage['final_status'],
                         {'edition': 'gsb-resume', 'pos': 3, 'last': '7/4',
                          'product_last': '7/4', 'blanks': 0, 'entered': True, 'pulse': 5})
        self.assertEqual(stage['action_count'], 5)

    def test_http_suspension_and_receipt_readback(self):
        home = self.root / 'http-hold'
        bed = self.provision_hold(home)
        with make_server(home, '127.0.0.1', 0) as server:
            thread = Thread(target=lambda: server.serve_forever(poll_interval=.01))
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'

            def call(path, payload=None):
                data = json.dumps(payload).encode() if payload is not None else None
                request = Request(base + path, data=data,
                                  headers={'Content-Type': 'application/json'} if data else {})
                with urlopen(request, timeout=2) as response:
                    return response.status, json.load(response)

            try:
                status, receipt = call('/press', product_request('gsb-hold', 'http-hold', 0, 2))
                self.assertEqual(status, 200)
                self.assertEqual(receipt['state'], 'suspended')
                status, readback = call('/receipt/gsb-hold/http-hold')
                self.assertEqual(status, 200)
                self.assertEqual(readback, receipt)
                _, bench = call('/bed/gsb-hold')
                self.assertEqual((bench['pos'], bench['pulse'], bench['last']), (0, 0, '0'))
                # Same ticket replay over HTTP returns the original suspension.
                _, replay = call('/press', product_request('gsb-hold', 'http-hold', 0, 2))
                self.assertEqual(replay, receipt)
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(bed.status('gsb-hold')['pulse'], 0)


class TestTradeoffAndDeviation(BenchCase):
    def test_tradeoff_numbers_and_off_spec_preservation(self):
        report = run_shift(self.root / 'shift')
        trade = report['stages']['part3_tradeoff']
        keep, wipe = trade['preserve'], trade['lower_peak']
        self.assertEqual(keep['receipt']['actual'], ['3', '4', '2'])
        self.assertEqual(keep['product_peak'], '7/2')
        self.assertEqual(keep['blank_balance'], 1)
        self.assertIsNone(keep['wipe_depth'])
        self.assertEqual(wipe['receipt']['actual'], ['3', '4', '2'])
        self.assertEqual(wipe['product_peak'], '3')
        self.assertEqual(wipe['wipe_depth'], '2')
        self.assertEqual(wipe['blank_balance'], 0)
        self.assertEqual(wipe['receipt']['plan']['prime_reason'], 'strict-peak-reduction')
        drift = report['stages']['part2_suspension']['metrology_deviation']
        self.assertEqual(drift['state'], 'off-spec')
        self.assertEqual(drift['actual'], ['5/2', '7/2'])
