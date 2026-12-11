"""Drive the two separate rooms, including material movement and timing."""
from fractions import Fraction as Q
from pathlib import Path
from statistics import median,quantiles
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc
from relieflab.bed.service import Bed
from relieflab.drive.service import Drive
from relieflab.edition.service import Editions
from relieflab.estimate.service import Estimate
from relieflab.readings.service import Readings
from relieflab.store import Stop,document
from .fixtures import EDITION,fragments,pattern,product,setup,witness


class Drill:
    def __init__(self, place):
        root = Path(place)
        self.root = root
        self.calibrator = root/'data'
        self.station = root/'press'
        self.artifact = root/'edition.json'
        self.readings = Readings(self.calibrator)
        self.issuer = Editions(self.calibrator)
        self.installer = Editions(self.station)
        self.bed = Bed(self.station)

    def calibrate(self, design=None, swapped=False):
        design = pattern() if design is None else design
        self.readings.patterns.create(design)
        pages = fragments()
        for page in reversed(pages) if swapped else pages:
            self.readings.accept(design['edition'],page)
        return Estimate(self.calibrator).fit(design['edition'])

    def ship(self, edition=EDITION, mode='preserve'):
        first = self.issuer.issue(edition,mode)
        self.issuer.export(edition,self.artifact)
        installed = self.installer.install(document(self.artifact))
        if first['tape']!=installed['tape']:
            raise Stop('this file belongs to a different edition')
        return installed

    def prepare(self, design=None, certificate=None, mode='preserve'):
        data = self.calibrate(design)
        edition = data['edition']
        tape = self.ship(edition,mode)
        mount = self.bed.mount(setup(edition) if certificate is None else certificate)
        return tape,mount

    def demo(self):
        card,initial = self.prepare()
        result = self.bed.press(product('ordinary'))
        return {'tape':card,'bench':initial,'delivery':result,'audit':self.installer.confirms(EDITION,result)}

    def fault(self):
        self.prepare()
        held = self.bed.press(product('wrong-position',1,2))
        good = self.bed.press(product('correct',0,3))
        reopened = Bed(self.station)
        repeated = reopened.press(product('wrong-position',1,2))
        return {'held':held,'good':good,'same_replay':repeated==held,'positions':reopened.status(EDITION)['pos'],
                'history':reopened.history(EDITION)['actions']}

    def reorder(self):
        a = self.calibrate()
        with TemporaryDirectory(prefix='relief-fragments-') as directory:
            b = Drill(directory).calibrate(swapped=True)
        return {'same_evidence':a['evidence']==b['evidence'],'same_model':a==b,'memory':a['memory']}

    def witness(self):
        tape,_ = self.prepare(design=pattern(depths=[3,3]),certificate=setup(blanks=1))
        ack = self.bed.witness(witness('before',4))
        reply = self.bed.press(product('product',0,2))
        rejected = self.bed.witness(witness('extra'))
        return {'tape':tape['tape'],'witness':ack,'product':reply,'extra':rejected,
                'result':self.bed.status(EDITION),'all_kept':Bed(self.station).receipt(EDITION,'before')==ack}

    def workstation(self):
        tape,first = self.prepare()
        curves = Drive(self.station).compare(EDITION,0,3,first['last'])
        issued = self.issuer.check_latest(EDITION)
        return {'tape':tape['tape'],'current_calibration':issued['same_evidence'],'drive_diagnostics':curves,
                'export_verified':self.installer.compare(EDITION,self.artifact)['same']}

    def bench(self, count):
        if not 5<=count<=1000:
            raise Stop('marks count must be in 5..1000')
        self.prepare(pattern([3]*count))
        intervals = []
        span = (count+7)//8
        tracemalloc.start()
        before = perf_counter()
        try:
            for i in range(0,count,span):
                start = perf_counter()
                done = self.bed.press(product(f'segment-{i}',i,min(span,count-i)))
                if done['state']!='pressed':
                    raise Stop('bench expected a printed mark')
                intervals.append(perf_counter()-start)
            duration = perf_counter()-before
            _,peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        return {'marks':count,'batches':len(intervals),'seconds':duration,'rate':count/duration,'p50_ms':median(intervals)*1000,
                'p95_ms':quantiles(intervals,n=20,method='inclusive')[18]*1000,'peak_traced_bytes':peak}

    def total(self):
        work = self.demo()
        data = self.bed.status(EDITION)
        measured = work['delivery']['actual']
        return {'edition':EDITION,'count':data['pos'],'physical_pulses':data['pulse'],
                'sum_depth':str(sum(map(Q,measured))),'sum_design':self.installer.depths(EDITION)['total_depth'],
                'journaled':self.bed.receipt(EDITION,'ordinary')==work['delivery']}

    def parcel_demo(self):
        self.calibrate(swapped=True)
        self.issuer.issue(EDITION,'preserve')
        self.issuer.export(EDITION,self.artifact)
        unclaimed = self.installer.intake(self.artifact)
        self.installer.install(document(self.artifact))
        subsequent = Editions(self.station).intake(self.artifact)
        return {'before':unclaimed,'after':subsequent,'same_package':unclaimed['tape']==subsequent['tape']}

    def replay_witness(self):
        self.prepare(certificate=setup(blanks=2))
        first = self.bed.witness(witness('review',2))
        cold = Bed(self.station)
        second = cold.witness(witness('review',2))
        return {'first':first,'replayed':first==second,'actual_blank_marks':cold.witness_strip(EDITION),
                'unchanged_cursor':cold.status(EDITION)['pos']==0}

    def segment_demo(self):
        expected = self.prepare(pattern([3,4,2,3]))[0]
        first = self.bed.press(product('opening',0,2))
        cold = Bed(self.station)
        second = cold.press(product('ending',2,2))
        return {'first':first,'second':second,'same_tape':first['tape']==second['tape']==expected['tape'],
                'journal':cold.totals(EDITION)}

    def shift(self):
        """Assertive GSB shift: WLS issuance, suspension, wipe trade-off, witness resume."""
        from relieflab.shift_rehearsal import run_shift
        return run_shift(Path(self.root) / 'shift')

    def shift_proofs(self):
        """Robustness matrix for the two task proofs across pages, order and masks."""
        from relieflab.shift_rehearsal import proof_robustness
        return proof_robustness(Path(self.root) / 'shift-proofs')
