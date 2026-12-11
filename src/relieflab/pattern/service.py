"""Manage intended depths, raw band scope and stock usage forecasts."""
from fractions import Fraction as Q
from relieflab.store import Stop,Store,count,name,seal
from .contracts import contour,difference_map,order,profile,summary,window


class Patterns:
    def __init__(self, home):
        self.archive = Store(home)

    def create(self, raw):
        work = order(raw)
        with self.archive.connect(True) as db:
            accepted = self.archive.put(db,'pattern','',work['edition'],work)
        return {**summary(work),'state':'recorded' if accepted else 'replayed','pattern':seal(work)}

    def get(self, edition):
        with self.archive.connect() as db:
            return self.archive.read(db,'pattern','',name(edition))

    def show(self, edition):
        work = self.get(edition)
        return {'edition':edition,'pattern':seal(work),'specification':work,'overview':summary(work)}

    def catalog(self):
        with self.archive.connect() as db:
            return [summary(work) for work in self.archive.folder(db,'pattern','')]

    def window(self, edition, start, length):
        values = window(self.get(edition),start,length)
        return {'edition':edition,'start':start,'stop':start+length,**profile(values)}

    def compare(self, earlier, later):
        left,right = [self.get(value) for value in (earlier,later)]
        changes = [{'position':p,'old':a,'new':b} for p,(a,b) in enumerate(zip(left['depths'],right['depths'])) if a!=b]
        n,m = [len(work['depths']) for work in (left,right)]
        return {'editions':[earlier,later],'same_stock':left['stock']==right['stock'],'changed':changes,
                'extra':list(range(n,m)),'removed':list(range(m,n))}

    def sample_sheet(self, edition):
        work = self.get(edition)
        return {'edition':edition,'stock':work['stock'],'measurement_labels':list(enumerate(work['coupons'],1)),
                'limit':work['limit']}

    def stock_sheet(self, stock):
        stock = name(stock)
        ink = [row for row in self.catalog() if row['stock']==stock]
        return {'stock':stock,'editions':[row['edition'] for row in ink], 'positions':sum(row['positions'] for row in ink),
                'samples':sum(row['sample_count'] for row in ink)}

    def segment_map(self, edition, stride):
        work = self.get(edition)
        stride = count(stride,1)
        stops = range(0,len(work['depths']),stride)
        out = [self.window(edition,start,min(stride,len(work['depths'])-start)) for start in stops]
        return {'edition':edition,'positions':len(work['depths']),'windows':out}

    def design_flags(self, edition):
        pattern = self.get(edition)
        depths = list(map(Q,pattern['depths']))
        limit = Q(pattern['limit'])
        if not depths:
            raise Stop('no design marks recorded')
        return {'edition':edition,'zero_marks':[k for k,d in enumerate(depths) if d==0],
                'over_direct_drive':[k for k,d in enumerate(depths) if d>limit],
                'mean_depth':str(sum(depths)/len(depths)), 'pattern':seal(pattern)}

    def repeated_depths(self, edition):
        tape = self.get(edition)
        index = {}
        for pos,depth in enumerate(tape['depths']):
            index.setdefault(depth,[]).append(pos)
        return {'edition':edition,'positions':len(tape['depths']),'repeated':[
            {'depth':depth,'positions':places} for depth,places in sorted(index.items(),key=lambda row:Q(row[0]))
            if len(places)>1]}

    def contours(self, edition, threshold):
        return {'edition':edition,**contour(self.get(edition),threshold)}

    def depth_change(self, first, second):
        a,b = [self.get(label) for label in (first,second)]
        return {'editions':[first,second],'match_stock':a['stock']==b['stock'],**difference_map(a,b)}

    def scale_preview(self, edition, ratio):
        from relieflab.store import number
        work = self.get(edition)
        ratio = number(ratio)
        if ratio<=0:
            raise Stop('positive depth scale expected')
        depths = [Q(value)*ratio for value in work['depths']]
        return {'edition':edition,'scale':str(ratio),**profile(depths),
                'above_direct_drive':sum(d>Q(work['limit']) for d in depths)}

    def reference(self, edition, raw):
        from relieflab.store import group
        work = self.get(edition)
        coordinates = [count(item,0,len(work['depths'])-1) for item in group(raw)]
        if len(coordinates)!=len(set(coordinates)):
            raise Stop('physical position listed twice')
        return {'edition':edition,'pattern':seal(work),'requested':coordinates,
                'targets':[{'position':i,'depth':work['depths'][i]} for i in coordinates]}
