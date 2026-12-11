from concurrent.futures import ThreadPoolExecutor
from sqlite3 import IntegrityError
from relieflab.bed.service import Bed
from relieflab.drill.fixtures import EDITION,product,setup,witness
from relieflab.store import Stop
from tests.support import BenchCase


class TestBed(BenchCase):
    def test_cold_replay_keeps_first_outcome_after_another_action(self):
        self.drill.prepare()
        bed = self.drill.bed
        held = bed.press(product('held',1,2))
        good = bed.press(product('good'))
        again = Bed(self.drill.station)
        self.assertEqual(held['state'],'cursor-hold')
        self.assertEqual(held['before'],held['after'])
        self.assertEqual(good['state'],'pressed')
        self.assertEqual(again.press(product('held',1,2)),held)
        self.assertEqual(len(again.history(EDITION)['actions']),2)

    def test_ticket_collision_across_operations_fails(self):
        self.drill.prepare()
        bed = self.drill.bed
        ack = bed.witness(witness('shared',4))
        with self.assertRaisesRegex(Stop,'ticket already recorded'):
            bed.press(product('shared'))
        self.assertEqual(bed.receipt(EDITION,'shared'),ack)
        self.assertEqual(bed.status(EDITION)['pos'],0)

    def test_legal_witness_spends_blank_without_consuming_print(self):
        tape,old = self.drill.prepare()
        bed = Bed(self.drill.station)
        proof = bed.witness(witness('blank',3))
        self.assertEqual(proof['actual'],'5')
        self.assertEqual(proof['before']['pos'],proof['after']['pos'])
        self.assertEqual(proof['after']['pulse'],1)
        self.assertEqual(proof['after']['last'],'3')
        self.assertEqual(proof['after']['product_last'],old['last'])
        self.assertEqual(proof['after']['blanks'],1)
        self.assertEqual(proof['tape'],tape['tape'])

    def test_lower_peak_physically_uses_one_blank(self):
        self.drill.prepare(mode='lower-peak')
        bed = self.drill.bed
        result = bed.press(product('peak'))
        self.assertEqual(result['plan']['peak'],'3')
        self.assertEqual(result['witness_depth'],'2')
        self.assertEqual(result['actual'],['3','4','2'])
        self.assertEqual(result['after']['blanks'],1)
        self.assertEqual(result['after']['pulse'],4)
        self.assertEqual(bed.witness_strip(EDITION)['spent_blanks'],1)

    def test_simulated_device_cannot_echo_target_on_off_spec(self):
        self.drill.prepare(certificate=setup(measured='1/4'))
        bed = self.drill.bed
        result = bed.press(product('disagreement'))
        self.assertEqual(result['state'],'off-spec')
        self.assertEqual(result['actual'],['2','15/4','9/8'])
        self.assertEqual(bed.marks(EDITION)['off_spec_count'],3)
        self.assertEqual(bed.status(EDITION)['pos'],3)

    def test_failed_receipt_insert_rolls_back_physical_state(self):
        self.drill.prepare()
        bed = self.drill.bed
        before = bed.status(EDITION)
        with bed.archive.connect(True) as db:
            db.execute("CREATE TRIGGER block_action BEFORE INSERT ON actions "
                       "BEGIN SELECT RAISE(ABORT, 'receipt blocked'); END")
        with self.assertRaisesRegex(IntegrityError,'receipt blocked'):
            bed.press(product('recover'))
        self.assertEqual(bed.status(EDITION),before)
        self.assertEqual(bed.history(EDITION)['actions'],[])
        with bed.archive.connect(True) as db:
            db.execute('DROP TRIGGER block_action')
        self.assertEqual(bed.press(product('recover'))['actual'],['3','4','2'])

    def test_two_simultaneous_tickets_cannot_double_feed(self):
        self.drill.prepare()
        def apply(ticket):
            return Bed(self.drill.station).press(product(ticket))
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcome = sorted(r['state'] for r in pool.map(apply,['a','b']))
        self.assertEqual(outcome,['cursor-hold','pressed'])
        self.assertEqual(self.drill.bed.totals(EDITION)['physical_contacts'],3)

    def test_mount_replay_does_not_reset_machine(self):
        self.drill.prepare()
        bed = self.drill.bed
        bed.press(product('start',0,1))
        result = Bed(self.drill.station).mount(setup())
        self.assertEqual(result['pos'],1)
        self.assertEqual(result['state'],'mounted-replay')
        with self.assertRaisesRegex(Stop,'different content'):
            bed.mount(setup(initial=0))
        self.assertEqual(bed.status(EDITION)['last'],'1')
