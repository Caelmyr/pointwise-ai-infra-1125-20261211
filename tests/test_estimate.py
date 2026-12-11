from relieflab.drill.fixtures import EDITION,fragments,pattern,sample
from relieflab.estimate.service import Estimate
from relieflab.store import Stop
from tests.support import BenchCase


class TestEstimate(BenchCase):
    def model(self):
        return Estimate(self.drill.calibrator)

    def test_batch_moments_merge_even_if_some_groups_are_small(self):
        fitted = self.drill.calibrate()
        observed = self.model().grouped(EDITION)
        self.assertEqual(observed['counts'],[1,1])
        self.assertEqual(observed['pooled'],fitted['joint_statistics'])
        self.assertEqual(observed['pooled']['incoming_squared'],'24')
        self.assertEqual(observed['pooled']['cross'],'12')

    def test_weighted_fraction_from_a_revised_coupon(self):
        self.drill.calibrate()
        revised = sample('near','3/2',1,'7/4','5/2',2)
        self.drill.readings.accept(EDITION,dict(fragments()[0],fragment='new',samples=[revised]))
        output = self.model().fit(EDITION)
        self.assertEqual(output['joint_statistics']['incoming_squared'],'173/8')
        self.assertEqual(output['joint_statistics']['cross'],'173/16')
        self.assertEqual(output['memory'],'1/2')

    def test_missing_coupon_blocks_estimate(self):
        self.drill.readings.patterns.create(pattern())
        self.drill.readings.accept(EDITION,fragments()[0])
        with self.assertRaisesRegex(Stop,'await 1 coupons'):
            self.model().fit(EDITION)

    def test_zero_incoming_support_stops_release(self):
        self.drill.readings.patterns.create(pattern())
        for batch in fragments():
            for row in batch['samples']:
                if row['visible']:
                    row['previous'] = 0
            self.drill.readings.accept(EDITION,batch)
        with self.assertRaisesRegex(Stop,'no witnessed previous drive'):
            self.model().fit(EDITION)

    def test_residual_forecast_and_chain_share_calibration(self):
        self.drill.calibrate()
        view = self.model()
        self.assertEqual(view.residual(EDITION)['error'],'0')
        self.assertEqual(view.forecast(EDITION,'1/2','3/2')['expected'],'7/4')
        self.assertEqual(view.per_force(EDITION,{'entering':2,'drives':[2,3]})['predicted_depths'],['3','4'])

    def test_subset_moments_identify_provenance(self):
        self.drill.calibrate()
        view = self.model()
        report = view.compare(EDITION,{'coupons':['near']})
        self.assertEqual(report['subset_model']['mass'],'2')
        self.assertEqual(report['full_model']['observations'],2)
        self.assertEqual(view.spans(EDITION)['range_previous'],['2','4'])
        self.assertEqual(view.support_by_previous(EDITION)['levels'][0]['coupons'],['near'])

    def test_omission_does_not_replace_issuing_evidence(self):
        reference = self.drill.calibrate()
        output = self.model().omission(EDITION)
        self.assertEqual(reference['evidence'],output['evidence'])
        self.assertEqual([r['remaining']['observations'] for r in output['omissions']],[1,1])
        self.assertEqual(self.model().proof(EDITION)['observations'],2)
