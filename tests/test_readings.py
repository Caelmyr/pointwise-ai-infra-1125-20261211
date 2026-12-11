from relieflab.drill.fixtures import EDITION,fragments,pattern,sample
from relieflab.store import Stop
from tests.support import BenchCase


class TestReadings(BenchCase):
    def setUp(self):
        super().setUp()
        self.tray = self.drill.readings
        self.tray.patterns.create(pattern())

    def test_mask_ignores_tail_fields(self):
        reply = self.tray.accept(EDITION,fragments()[1])
        self.assertEqual((reply['samples'],reply['masked']),(1,1))
        state = self.tray.evidence(EDITION)
        self.assertFalse(state['ready'])
        self.assertEqual(state['pending'],['near'])

    def test_idempotent_rearrangement_of_page(self):
        batch = fragments()[1]
        old = self.tray.accept(EDITION,batch)
        batch['samples'].reverse()
        altered = self.tray.accept(EDITION,batch)
        self.assertEqual((old['state'],altered['state']),('accepted','replayed'))
        self.assertEqual(len(self.tray.pages(EDITION)),1)

    def test_duplicate_physical_coupon_keeps_evidence(self):
        fitted = self.drill.calibrate()
        mirror = dict(fragments()[0],fragment='repeat')
        self.tray.accept(EDITION,mirror)
        self.assertEqual(self.tray.claim_totals(EDITION)['replayed'],1)
        self.assertEqual(self.tray.evidence(EDITION)['evidence'],fitted['evidence'])
        self.assertEqual(self.tray.overlap(EDITION,'first','repeat')['replicated'][0][0],'near')

    def test_equal_revision_conflict_has_two_physical_sources(self):
        self.drill.calibrate()
        disputed = sample('far',4,1,4)
        self.tray.accept(EDITION,dict(fragments()[1],fragment='elsewhere',samples=[disputed]))
        diag = self.tray.resolution(EDITION)['coupons'][0]
        self.assertEqual((diag['state'],diag['sources']),('disputed',['elsewhere','rest']))
        self.assertEqual(self.tray.needed(EDITION)['remeasure'][0]['minimum_revision'],2)
        corrected = dict(disputed,revision=2,depth=3)
        self.tray.accept(EDITION,dict(fragments()[1],fragment='repaired',samples=[corrected]))
        self.assertTrue(self.tray.evidence(EDITION)['ready'])
        self.assertEqual(self.tray.origin(EDITION,'far')['trace'][0]['revision'],2)

    def test_foreign_coupon_stops_the_whole_page(self):
        page = fragments()[0]
        page['samples'].append(sample('alien',1,2,3))
        with self.assertRaisesRegex(Stop,'unknown physical sample'):
            self.tray.accept(EDITION,page)
        self.assertEqual(self.tray.pages(EDITION),[])

    def test_removing_fragment_changes_ready_only_if_last_source(self):
        self.drill.calibrate()
        self.tray.accept(EDITION,dict(fragments()[0],fragment='backing'))
        self.assertTrue(self.tray.without(EDITION,'first')['would_be_ready'])
        self.assertEqual(self.tray.without(EDITION,'rest')['would_lose'],['far'])

    def test_earlier_revision_after_later_is_ignored(self):
        self.drill.calibrate()
        before = self.tray.evidence(EDITION)['evidence']
        self.tray.accept(EDITION,dict(fragments()[0],fragment='update',samples=[sample('near',2,1,2,2,5)]))
        newest = self.tray.evidence(EDITION)['evidence']
        self.tray.accept(EDITION,dict(fragments()[0],fragment='late',samples=[sample('near',2,1,20,2,4)]))
        self.assertNotEqual(newest,before)
        self.assertEqual(self.tray.evidence(EDITION)['evidence'],newest)
