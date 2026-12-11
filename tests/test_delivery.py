"""Cross-room regression checks for existing valid hand-offs and recovery."""
from contextlib import redirect_stdout
from io import StringIO
import json
from relieflab.__main__ import main
from relieflab.bed.service import Bed
from relieflab.drill.fixtures import EDITION,fragments,pattern,product,sample,setup,witness
from relieflab.edition.service import Editions
from relieflab.store import Stop,document
from tests.support import BenchCase


class TestDelivery(BenchCase):
    def invoke(self, location, action, *args):
        output = StringIO()
        with redirect_stdout(output):
            main(['--home',str(location),action,*map(str,args)])
        return json.loads(output.getvalue())

    def write(self, filename, value):
        location = self.root/filename
        location.write_text(json.dumps(value))
        return location

    def test_issue_on_one_room_and_readback_on_another(self):
        producer,receiver = self.drill.calibrator,self.drill.station
        def publish(action,*args):
            return self.invoke(producer,action,*args)
        publish('pattern',self.write('pattern.json',pattern()))
        for page in reversed(fragments()):
            self.assertEqual(publish('receive',EDITION,self.write(page['fragment']+'.json',page))['state'],'accepted')
        self.assertEqual(publish('fit',EDITION)['memory'],'1/2')
        issued = publish('issue',EDITION,'preserve')
        band = self.root/'transfer.json'
        publish('export',EDITION,band)
        self.assertEqual(self.invoke(receiver,'install',band)['tape'],issued['tape'])
        self.assertEqual(self.invoke(receiver,'mount',self.write('setup.json',setup()))['pos'],0)
        first = self.invoke(receiver,'press',self.write('first.json',product('start',0,2)))
        self.assertEqual(first['actual'],['3','4'])
        last = self.invoke(receiver,'press',self.write('last.json',product('finish',2,1)))
        self.assertEqual(last['actual'],['2'])
        self.assertEqual(self.invoke(receiver,'receipt',EDITION,'start'),first)
        self.assertEqual(self.invoke(receiver,'totals',EDITION)['remaining'],0)

    def test_already_issued_contents_remain_usable_after_pending_revision(self):
        issued,_ = self.drill.prepare()
        bad = dict(fragments()[1],fragment='conflict',samples=[sample('far',4,1,4)])
        self.drill.readings.accept(EDITION,bad)
        with self.assertRaises(Stop):
            self.drill.issuer.issue(EDITION,'preserve')
        self.assertEqual(document(self.drill.artifact)['tape'],issued['tape'])
        self.assertEqual(self.drill.installer.info(EDITION)['tape'],issued['tape'])
        good = Bed(self.drill.station).press(product('old-tape'))
        self.assertEqual(good['state'],'pressed')
        self.assertEqual(good['actual'],['3','4','2'])

    def test_no_blanks_needs_no_synthetic_reset_for_feasible_product(self):
        issued,_ = self.drill.prepare(certificate=setup(blanks=0),mode='lower-peak')
        empty = self.drill.bed.witness(witness('no-sheet',3))
        self.assertEqual(empty['state'],'blank-hold')
        self.assertEqual(empty['after'],empty['before'])
        printed = self.drill.bed.press(product('deliver'))
        self.assertEqual(printed['tape'],issued['tape'])
        self.assertEqual(printed['actual'],['3','4','2'])
        self.assertEqual(printed['plan']['peak'],'7/2')
        self.assertIsNone(printed['witness_depth'])
        self.assertEqual(self.drill.bed.totals(EDITION)['physical_contacts'],3)

    def test_same_peak_keeps_spare_blank(self):
        self.drill.prepare(design=pattern([2,3]),certificate=setup(initial=0,blanks=1),mode='lower-peak')
        printed = self.drill.bed.press(product('tie',0,2))
        self.assertEqual(printed['actual'],['2','3'])
        self.assertEqual(printed['plan']['peak'],'2')
        self.assertEqual(printed['after']['blanks'],1)
        self.assertEqual(self.drill.bed.witness_strip(EDITION)['automatic'],[])

    def test_automatic_entry_sheet_can_only_be_used_at_opening(self):
        self.drill.prepare(certificate=setup(blanks=2),mode='lower-peak')
        first = self.drill.bed.press(product('opening',0,2))
        self.assertEqual(first['witness_depth'],'2')
        bed = Bed(self.drill.station)
        tail = bed.press(product('tail',2,1))
        self.assertIsNone(tail['witness_depth'])
        self.assertEqual(tail['actual'],['2'])
        self.assertEqual(bed.witness_strip(EDITION)['spent_blanks'],1)
        self.assertEqual(bed.status(EDITION)['pulse'],4)

    def test_right_and_left_drive_limits_are_inclusive(self):
        self.drill.prepare(design=pattern([4,2]),certificate=setup(initial=0))
        given = self.drill.bed.press(product('both-limits',0,2))
        self.assertEqual(given['plan']['efforts'],['4','0'])
        self.assertEqual(given['actual'],['4','2'])
        self.assertEqual(given['after']['last'],'0')
        self.assertEqual(given['after']['pulse'],2)

    def test_invalid_witness_does_not_consume_available_material(self):
        self.drill.prepare()
        bed = self.drill.bed
        limit = bed.witness(witness('blocked',5))
        self.assertEqual(limit['state'],'limit-hold')
        self.assertEqual(limit['before'],limit['after'])
        proof = bed.witness(witness('legitimate',4))
        self.assertEqual(proof['state'],'witnessed')
        self.assertEqual(proof['after']['blanks'],1)
        self.assertEqual(Bed(self.drill.station).receipt(EDITION,'blocked'),limit)

    def test_first_pulse_and_attempts_are_distinct_in_audit(self):
        self.drill.prepare()
        bed = self.drill.bed
        bed.press(product('wrong',2,1))
        bed.witness(witness('sheet',4))
        bed.press(product('sheet-start',0,2))
        bed.press(product('sheet-end',2,1))
        contacts = bed.totals(EDITION)
        self.assertEqual(contacts['reported_contacts'],4)
        self.assertEqual(contacts['physical_contacts'],4)
        self.assertEqual(contacts['off_spec'],0)
        marks = bed.marks(EDITION)['marks']
        self.assertEqual([row['position'] for row in marks],[0,1,2])
        self.assertEqual([row['ticket'] for row in marks],['sheet-start','sheet-start','sheet-end'])

    def test_rooms_do_not_share_a_database(self):
        self.drill.prepare()
        workshop = Editions(self.drill.calibrator)
        bench = Editions(self.drill.station)
        self.assertNotEqual(workshop.archive.path,bench.archive.path)
        self.assertEqual(workshop.info(EDITION)['tape'],bench.info(EDITION)['tape'])
        with self.assertRaisesRegex(Stop,'no bench certificate'):
            Bed(self.drill.calibrator).status(EDITION)
        self.assertEqual(self.drill.bed.status(EDITION)['pos'],0)

    def test_one_room_can_hold_two_independent_editions(self):
        self.drill.prepare()
        worker = self.drill.calibrator
        station = self.drill.station
        short = pattern([3,2],edition='elm')
        self.invoke(worker,'pattern',self.write('elm-pattern.json',short))
        for fragment in fragments():
            self.invoke(worker,'receive','elm',self.write(fragment['fragment']+'.json',fragment))
        self.invoke(worker,'issue','elm','preserve')
        portable = self.root/'elm-band.json'
        self.invoke(worker,'export','elm',portable)
        self.invoke(station,'install',portable)
        self.invoke(station,'mount',self.write('elm-set.json',setup('elm')))
        elm = self.drill.bed.press(product('same-id',0,2,'elm'))
        willow = self.drill.bed.press(product('same-id',0,3,EDITION))
        self.assertEqual(elm['actual'],['3','2'])
        self.assertEqual(willow['actual'],['3','4','2'])
        self.assertNotEqual(elm['tape'],willow['tape'])
