from relieflab.drive.service import Drive
from relieflab.drill.fixtures import EDITION
from relieflab.store import Stop
from tests.support import BenchCase


class TestDrive(BenchCase):
    def ready(self):
        self.drill.prepare()
        return Drive(self.drill.station)

    def test_fractions_keep_exact_forces_in_order(self):
        result = self.ready().dry_run(EDITION,0,3,4)
        self.assertEqual(result['efforts'],['1','7/2','1/4'])
        self.assertEqual(result['target'],['3','4','2'])
        self.assertEqual(result['peak'],'7/2')

    def test_reset_candidate_compares_against_same_marks(self):
        result = self.ready().compare(EDITION,0,3,4)
        self.assertEqual(result['preserved']['target'],result['after_zero_witness']['target'])
        self.assertEqual(result['after_zero_witness']['efforts'],['3','5/2','3/4'])
        self.assertEqual(result['peak_reduction'],'1/2')

    def test_readback_has_independent_contact_coefficient(self):
        result = self.ready().contact(EDITION,0,3,4,'1/4')
        self.assertEqual(result['report']['actual'],['2','15/4','9/8'])
        self.assertFalse(result['report']['meets_design'])

    def test_simulator_reports_last_spring_depth(self):
        raw = {'previous':4,'memory':'1/2','drives':[1,'7/2','1/4']}
        result = self.ready().simulate(EDITION,raw)
        self.assertEqual(result['depths'],['3','4','2'])
        self.assertEqual(result['unload_depth'],'1/8')
        self.assertEqual(result['depth_sum'],'9')

    def test_clearance_checks_input_before_preview(self):
        machine = self.ready()
        with self.assertRaisesRegex(Stop,'incoming force'):
            machine.clearance(EDITION,0,3,-1)
        result = machine.clearance(EDITION,0,3,4)
        self.assertEqual(result['drives'][1]['spare_high'],'1/2')
        self.assertEqual(result['saturated'],[])

    def test_inspection_pulse_changes_subsequent_shape(self):
        result = self.ready().shape(EDITION,4,2)
        self.assertEqual(result['readings'],['4','3','1'])
        self.assertEqual(result['entry'],'4')

    def test_compare_independent_contacts_without_mutating_bed(self):
        machine = self.ready()
        before = self.drill.bed.status(EDITION)
        result = machine.compare_contacts(EDITION,0,3,4,'1/2','1/4')
        self.assertFalse(result['same_depth'])
        self.assertEqual(result['max_error_difference'],'1')
        self.assertEqual(self.drill.bed.status(EDITION),before)
