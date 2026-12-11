"""Small ordinary editions and independent instrument certificates."""
EDITION = 'willow'


def pattern(depths=None, edition=EDITION, limit=4):
    return {'edition':edition,'stock':'cotton','depths':[3,4,2] if depths is None else depths,
            'coupons':['near','far'],'limit':limit}


def sample(coupon, previous, effort, depth, weight=1, revision=1):
    return {'coupon':coupon,'previous':previous,'effort':effort,'depth':depth,
            'weight':weight,'revision':revision,'visible':True}


def fragments():
    blank = {k:None for k in ('coupon','previous','effort','depth','weight','revision')}
    blank['visible'] = False
    return [{'fragment':'first','stock':'cotton','samples':[sample('near',2,1,2,2)]},
            {'fragment':'rest','stock':'cotton','samples':[sample('far',4,1,3),blank]}]


def setup(edition=EDITION, initial=4, blanks=2, measured='1/2'):
    return {'edition':edition,'stock':'cotton','initial':initial,'blank_count':blanks,'measured_memory':measured}


def product(ticket, start=0, span=3, edition=EDITION):
    return {'edition':edition,'ticket':ticket,'start':start,'span':span}


def witness(ticket, effort=1, edition=EDITION):
    return {'edition':edition,'ticket':ticket,'effort':effort}
