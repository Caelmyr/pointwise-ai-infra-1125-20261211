"""Receive distributed sample sheets and query observation coverage."""
from relieflab.pattern.service import Patterns
from relieflab.store import Stop,name
from .shards import inventory,provenance,read_fragment,reduce


class Readings:
    def __init__(self, home):
        self.patterns = Patterns(home)
        self.archive = self.patterns.archive

    def accept(self, edition, raw):
        page = read_fragment(raw,self.patterns.get(edition))
        with self.archive.connect(True) as db:
            fresh = self.archive.put(db,'page',edition,page['fragment'],page)
        return {**inventory([page])[0],'edition':edition,'state':'accepted' if fresh else 'replayed'}

    def pages(self, edition):
        self.patterns.get(edition)
        with self.archive.connect() as db:
            return self.archive.folder(db,'page',edition)

    def evidence(self, edition):
        pattern = self.patterns.get(edition)
        return {'edition':edition,**reduce(pattern,self.pages(edition))}

    def list(self, edition):
        return {'edition':edition,'fragments':inventory(self.pages(edition))}

    def origin(self, edition, label):
        if name(label) not in self.patterns.get(edition)['coupons']:
            raise Stop('unknown sample for trace')
        return {'edition':edition,'coupon':label,'trace':provenance(self.pages(edition),label)}

    def needed(self, edition):
        proof = self.evidence(edition)
        provisional = [{'coupon':label,'minimum_revision':1,'issue':'missing'} for label in proof['pending']]
        repeated = [{'coupon':row['coupon'],'minimum_revision':row['revision']+1,'issue':'conflict'} for row in proof['conflicts']]
        return {'edition':edition,'remeasure':provisional+repeated}

    def without(self, edition, fragment):
        all_pages = self.pages(edition)
        other = [row for row in all_pages if row['fragment']!=name(fragment)]
        if len(other)==len(all_pages):
            raise Stop('unknown fragment')
        spec = self.patterns.get(edition)
        before,after = (reduce(spec,pages) for pages in (all_pages,other))
        return {'edition':edition,'fragment':fragment,'were_ready':before['ready'],'would_be_ready':after['ready'],
                'would_dispute':after['conflicts'],'would_lose':sorted(set(after['pending'])-set(before['pending']))}

    def overlap(self, edition, first, second):
        pages = {row['fragment']:row for row in self.pages(edition)}
        if any(name(label) not in pages for label in (first,second)):
            raise Stop('unknown fragment for comparison')
        left,right = [{tuple(row) for row in pages[label]['samples']} for label in (first,second)]
        return {'edition':edition,'fragments':[first,second], 'replicated':sorted(map(list,left&right)),
                'left_only':len(left-right),'right_only':len(right-left)}

    def claim_totals(self, edition):
        pages = self.pages(edition)
        tokens = [tuple(row) for p in pages for row in p['samples']]
        proof = self.evidence(edition)
        return {'edition':edition,'pages':len(pages),'claims':len(tokens),'replayed':len(tokens)-len(set(tokens)),
                'usable':len(proof['active']),'masked':sum(p['masked'] for p in pages),'evidence':proof['evidence']}

    def latest_sources(self, edition):
        pages = self.pages(edition)
        outcomes = self.evidence(edition)
        return {'edition':edition,'sources':{
            label:sorted({row['fragment'] for row in provenance(pages,label) if row['latest']})
            for label in self.patterns.get(edition)['coupons']}, 'digest':outcomes['evidence']}

    def resolution(self, edition):
        active = self.evidence(edition)
        sources = self.latest_sources(edition)['sources']
        others = [{'coupon':key,'state':'missing','sources':[]} for key in active['pending']]
        rows = [{'coupon':key,'state':'certified','revision':rev,'sources':sources[key]}
                for key,rev,*_ in active['active']]
        ties = [{'coupon':hit['coupon'],'state':'disputed','revision':hit['revision'],'sources':sources[hit['coupon']]}
                for hit in active['conflicts']]
        return {'edition':edition,'evidence':active['evidence'],'coupons':sorted([*rows,*others,*ties],key=lambda r:r['coupon'])}

    def foreign_check(self, edition, filename):
        from relieflab.store import document
        raw = document(filename)
        validated = read_fragment(raw,self.patterns.get(edition))
        ext = {tuple(row[:2]) for row in validated['samples']}
        rows = self.evidence(edition)['active']
        active = {tuple(row[:2]) for row in rows}
        return {'edition':edition,'fragment':validated['fragment'],'proposed':len(ext),'overlap':sorted(map(list,ext&active)),
                'new_revisions':sorted(map(list,ext-active)),'mask_count':validated['masked']}

    def revision_histogram(self, edition):
        outcomes = self.evidence(edition)
        by_revision = {}
        for _,revision,*_ in outcomes['active']:
            by_revision[revision] = by_revision.get(revision,0)+1
        return {'edition':edition,'active_revisions':[{'revision':key,'coupons':quantity}
                for key,quantity in sorted(by_revision.items())], 'max_revision':max(by_revision,default=None),
                'disputes':len(outcomes['conflicts']),'pending':len(outcomes['pending'])}

    def comparison(self, first, second):
        left,right = [self.evidence(edition) for edition in (first,second)]
        a,b = [set(row[0] for row in proof['active']) for proof in (left,right)]
        return {'editions':[first,second],'compatible':left['ready'] and right['ready'],
                'stable_evidence':left['evidence']==right['evidence'],'shared_coupons':sorted(a&b),
                'exclusive_coupons':[sorted(a-b),sorted(b-a)]}
