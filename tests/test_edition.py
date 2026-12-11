from relieflab.drill.fixtures import EDITION,fragments,pattern,sample
from relieflab.edition.service import Editions
from relieflab.store import Stop,document
from tests.support import BenchCase


class TestEdition(BenchCase):
    def issued(self):
        self.drill.calibrate()
        return self.drill.ship()

    def test_offline_transfer_contains_exact_fields(self):
        card = self.issued()
        loaded = Editions(self.drill.station).open(EDITION)
        self.assertEqual(loaded['tape'],card['tape'])
        self.assertEqual(loaded['memory'],'1/2')
        self.assertEqual(loaded['design']['depths'],['3','4','2'])
        self.assertNotEqual(self.drill.installer.archive.path,self.drill.issuer.archive.path)

    def test_changed_depth_fails_digest(self):
        self.issued()
        raw = document(self.drill.artifact)
        raw['design']['depths'][1] = '5'
        with self.assertRaisesRegex(Stop,'digest disagree'):
            self.drill.installer.install(raw)
        self.assertEqual(self.drill.installer.info(EDITION)['depth_span'],['2','4'])

    def test_foreign_installed_pattern_cannot_be_replaced(self):
        self.drill.calibrate()
        self.drill.issuer.issue(EDITION,'preserve')
        self.drill.issuer.export(EDITION,self.drill.artifact)
        from relieflab.pattern.service import Patterns
        Patterns(self.drill.station).create(pattern([1,2]))
        self.assertEqual(self.drill.installer.intake(self.drill.artifact)['state'],'different-pattern')
        with self.assertRaisesRegex(Stop,'different content'):
            self.drill.installer.install(document(self.drill.artifact))
        self.assertEqual(self.drill.installer.due()['pending'],[EDITION])

    def test_replayed_adoption_keeps_payload(self):
        first = self.issued()
        second = self.drill.ship()
        self.assertEqual((second['state'],second['tape']),('replayed',first['tape']))
        self.assertEqual(self.drill.installer.checksheet(EDITION)['cover'],[0,3])
        self.assertTrue(self.drill.installer.compare(EDITION,self.drill.artifact)['same'])

    def test_export_existing_file_never_overwrites(self):
        self.issued()
        path = self.root/'other.json'
        path.write_text('{}')
        with self.assertRaisesRegex(Stop,'different delivery file'):
            self.drill.issuer.export(EDITION,path)
        self.assertEqual(document(path),{})

    def test_more_recent_coupons_do_not_mutate_issued_tape(self):
        card = self.issued()
        revised = sample('near',2,1,2,2,2)
        self.drill.readings.accept(EDITION,dict(fragments()[0],fragment='update',samples=[revised]))
        self.assertFalse(self.drill.issuer.check_latest(EDITION)['same_evidence'])
        with self.assertRaisesRegex(Stop,'different content'):
            self.drill.issuer.issue(EDITION,'preserve')
        self.assertEqual(self.drill.installer.window(EDITION,1,2)['tape'],card['tape'])

    def test_after_export_mode_cannot_change_for_same_band(self):
        self.issued()
        with self.assertRaisesRegex(Stop,'different content'):
            self.drill.issuer.issue(EDITION,'lower-peak')
        self.assertEqual(self.drill.installer.register()['installed'][0]['mode'],'preserve')
        self.assertEqual(self.drill.installer.depths(EDITION)['total_depth'],'9')
