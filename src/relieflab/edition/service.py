"""Compile, export and inspect the edition adopted by an offline press."""
from fractions import Fraction as Q
from pathlib import Path
from tempfile import NamedTemporaryFile
from relieflab.estimate.service import Estimate
from relieflab.store import Stop,Store,document,encode,name
from .tape import bind,brief,checksheet,difference,local,verify


class Editions:
    def __init__(self, root):
        self.archive = Store(root)
        self.root = root

    def issue(self, edition, mode):
        study = Estimate(self.root)
        model = study.fit(edition)
        design = study.coupons.patterns.get(edition)
        return self.install(bind(design,model['memory'],model['evidence'],mode))

    def install(self, spec):
        tape = verify(spec)
        work = tape['design']
        edition = work['edition']
        with self.archive.connect(True) as db:
            self.archive.put(db,'pattern','',edition,work)
            fresh = self.archive.put(db,'tape',edition,'adopted',tape)
        return {**brief(tape),'state':'installed' if fresh else 'replayed'}

    def open(self, edition):
        with self.archive.connect() as db:
            return verify(self.archive.read(db,'tape',name(edition),'adopted'))

    def info(self, edition):
        return brief(self.open(edition))

    def export(self, edition, filename):
        tape = self.open(edition)
        target = Path(filename)
        target.parent.mkdir(parents=True,exist_ok=True)
        with NamedTemporaryFile(dir=target.parent,mode='w',encoding='utf8',delete=False) as file:
            pending = Path(file.name)
            try:
                file.write(encode(tape)+'\n')
                file.flush()
                try:
                    target.hardlink_to(pending)
                except FileExistsError:
                    if document(target)!=tape:
                        raise Stop('already holding a different delivery file')
            finally:
                pending.unlink()
        return brief(tape)

    def compare(self, edition, filename):
        return {'edition':edition,**difference(self.open(edition),verify(document(filename)))}

    def window(self, edition, start, span):
        return {'edition':edition,**local(self.open(edition),start,span)}

    def intake(self, filename):
        tape = verify(document(filename))
        edition = tape['design']['edition']
        with self.archive.connect() as db:
            resident = self.archive.lookup(db,'tape',edition,'adopted')
            spec = self.archive.lookup(db,'pattern','',edition)
        if resident is not None:
            state = 'replay' if resident==tape else 'different-tape'
        elif spec is not None and spec!=tape['design']:
            state = 'different-pattern'
        else:
            state = 'installable'
        return {'edition':edition,'state':state,'tape':tape['tape'],'mode':tape['mode']}

    def register(self):
        with self.archive.connect() as db:
            names = [row['edition'] for row in self.archive.folder(db,'pattern','')]
            tapes = [self.archive.lookup(db,'tape',label,'adopted') for label in names]
        return {'installed':[brief(tape) for tape in tapes if tape is not None]}

    def check_latest(self, edition):
        model = Estimate(self.root).coupons.evidence(edition)
        card = self.open(edition)
        return {'edition':edition,'adopted':card['evidence'],'current':model['evidence'],
                'same_evidence':model['ready'] and card['evidence']==model['evidence']}

    def checksheet(self, edition):
        return checksheet(self.open(edition))

    def depths(self, edition):
        tape = self.open(edition)
        depths = list(map(Q,tape['design']['depths']))
        return {'edition':edition,'tape':tape['tape'],'quantity':len(depths),'total_depth':str(sum(depths)),
                'deeper_than_drive':sum(d>Q(tape['design']['limit']) for d in depths)}

    def confirms(self, edition, raw):
        tape = self.open(edition)
        if not isinstance(raw,dict):
            raise Stop('expected receipt object')
        return {'edition':edition,'expected':tape['tape'],'received':raw.get('tape'),
                'bound':raw.get('edition')==edition and raw.get('tape')==tape['tape'], 'mode':tape['mode']}

    def compare_segments(self, edition, left, right, width):
        previous,revised = [self.window(edition,index,width) for index in (left,right)]
        a,b = [list(map(Q,row['depths'])) for row in (previous,revised)]
        delta = [old-new for old,new in zip(a,b)]
        return {'edition':edition,'tape':previous['tape'],'positions':[left,right], 'span':width,
                'different_positions':[i for i,value in enumerate(delta) if value],
                'max_difference':str(max(map(abs,delta))), 'equal_sum':sum(a)==sum(b)}

    def due(self):
        with self.archive.connect() as db:
            names = [row['edition'] for row in self.archive.folder(db,'pattern','')]
            occupied = [e for e in names if self.archive.lookup(db,'tape',e,'adopted') is not None]
        return {'registered':len(names),'installed':sorted(occupied),'pending':sorted(set(names)-set(occupied))}

    def export_checklist(self, edition):
        ticket = self.checksheet(edition)
        return {'edition':edition,'must_match':['edition','stock','format','proof'],'identity':ticket['tape'],
                'last_position':ticket['cover'][1]-1,'evidence':ticket['proof'],'stock':ticket['stock']}

    def two_room_receipt(self, edition, filename):
        from pathlib import Path
        path = Path(filename)
        info = self.confirms(edition,document(path))
        return {**info,'file':path.name}
