"""Run product presses and independent witness impressions on one machine."""
from fractions import Fraction as Q
import json
from relieflab.drive import public,report,strategy
from relieflab.drive.contracts import coupon,press_mark,product
from relieflab.edition.service import Editions
from relieflab.pattern.contracts import material,window
from relieflab.store import Stop,name,seal
from . import ledger


class Bed:
    def __init__(self, home):
        self.tapes = Editions(home)
        self.archive = self.tapes.archive

    def mount(self, raw):
        tape = self.tapes.open(raw.get('edition') if isinstance(raw,dict) else None)
        certificate = material(raw,tape['design'])
        edition = certificate['edition']
        with self.archive.connect(True) as db:
            new = self.archive.put(db,'bench',edition,'setup',certificate)
            if new:
                db.execute('INSERT INTO machines VALUES (?,?,?,?,?,?,?)',
                           (edition,0,certificate['initial'],certificate['initial'],certificate['blank_count'],0,0))
            return {'edition':edition,'tape':tape['tape'],'certificate':seal(certificate),
                    'state':'mounted' if new else 'mounted-replay',**ledger.view(ledger.state(db,edition))}

    def witness(self, raw):
        return self._execute(coupon(raw))

    def press(self, raw):
        return self._execute(product(raw))

    def _execute(self, event):
        edition = event['edition']
        tape = self.tapes.open(edition)
        with self.archive.connect(True) as db:
            existing = ledger.read_existing(db,event)
            if existing is not None:
                return existing
            state = ledger.state(db,edition)
            proof = self.archive.read(db,'bench',edition,'setup')
            common = {**event,'tape':tape['tape'],'certificate':seal(proof),'before':ledger.view(state)}
            if event['kind']=='witness':
                result, next_state = self._witness(event,state,tape,proof)
            else:
                result, next_state = self._press(event,state,tape,proof)
            if next_state!=state:
                ledger.commit(db,edition,next_state)
            receipt = {**common,**result,'after':ledger.view(next_state)}
            ledger.record(db,event,receipt)
            return receipt

    def _witness(self,event,state,tape,proof):
        if not state['blanks']:
            return {'state':'blank-hold'},state
        drive = Q(event['effort'])
        if drive>Q(tape['design']['limit']):
            return {'state':'limit-hold'},state
        actual = press_mark(proof['measured_memory'],state['last'],drive)
        return {'state':'witnessed','actual':str(actual)}, {**state,'last':drive,'pulse':state['pulse']+1,
                                                           'blanks':state['blanks']-1}

    def _press(self,event,state,tape,proof):
        start,span = [event[key] for key in ('start','span')]
        if start!=state['pos']:
            return {'state':'cursor-hold'},state
        values = window(tape['design'],start,span)
        candidate = strategy(tape,state,values)
        description = public(candidate)
        if candidate['state']!='ready':
            # No compliant drive exists for the whole segment under the issued
            # coefficient and the station's current physical last beat.  Leave
            # a journaled, re-readable suspension receipt; the band cursor, the
            # device last beat, witness sheets and pulse count stay untouched.
            return {'state':'suspended',
                    'reason':'segment-has-no-compliant-drive',
                    'plan':description,'target':list(map(str,values)),
                    'violations':description.get('violations',[])},state
        prior = state['last']
        blank = None
        if candidate['prime']:
            blank = str(press_mark(proof['measured_memory'],prior,Q(0)))
            prior = Q(0)
        actual = report(values,prior,candidate['efforts'],proof['measured_memory'])
        nxt = {**state,'pos':start+span,'last':candidate['efforts'][-1],'product_last':candidate['efforts'][-1],
               'blanks':state['blanks']-int(candidate['prime']),'entered':True,
               'pulse':state['pulse']+span+int(candidate['prime'])}
        return {'state':'pressed' if actual['meets_design'] else 'off-spec','plan':description,'witness_depth':blank,**actual},nxt

    def status(self, edition):
        with self.archive.connect() as db:
            current = ledger.state(db,name(edition))
        return {'edition':edition,**ledger.view(current)}

    def receipt(self, edition, ticket):
        with self.archive.connect() as db:
            row = ledger.claim(db,name(edition),name(ticket))
        if row is None:
            raise Stop('unknown receipt')
        return json.loads(row[1])

    def history(self, edition):
        with self.archive.connect() as db:
            self.archive.read(db,'tape',name(edition),'adopted')
            return {'edition':edition,'actions':ledger.history(db,edition)}

    def witness_record(self, edition):
        with self.archive.connect() as db:
            proof = self.archive.read(db,'bench',name(edition),'setup')
        return {**proof,'certificate':seal(proof)}

    def marks(self, edition):
        actions = self.history(edition)['actions']
        products = [row for row in actions if row.get('kind')=='product' and 'actual' in row]
        print_marks = [{'position':row['start']+cursor,'target':aim,'depth':actual,'ticket':row['ticket']}
                       for row in products for cursor,(aim,actual) in enumerate(zip(row['target'],row['actual']))]
        return {'edition':edition,'marks':print_marks,'product_count':len(print_marks),
                'off_spec_count':sum(row['target']!=row['depth'] for row in print_marks)}

    def witness_strip(self, edition):
        events = self.history(edition)['actions']
        products = [{'source':'entry-reset','ticket':row['ticket'],'depth':row['witness_depth']}
                    for row in events if row.get('witness_depth') is not None]
        checks = [{'source':'manual-witness','ticket':row['ticket'],'depth':row['actual']}
                  for row in events if row['state']=='witnessed']
        return {'edition':edition,'automatic':products,'manual':checks,'spent_blanks':len(products)+len(checks)}

    def totals(self, edition):
        tape = self.tapes.info(edition)
        actual = self.marks(edition)
        counts = self.status(edition)
        coupons = self.witness_strip(edition)
        return {'edition':edition,'tape':tape['tape'],'remaining':tape['positions']-counts['pos'],
                'physical_contacts':counts['pulse'],'reported_contacts':actual['product_count']+coupons['spent_blanks'],
                'off_spec':actual['off_spec_count']}
