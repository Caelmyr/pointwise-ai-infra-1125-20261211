"""Offline design proof with deliberate separation of target and device commands."""
from fractions import Fraction as Q
import re
from relieflab.pattern.contracts import order,summary,window
from relieflab.store import Stop,number,schema,seal


def bind(plan, memory, evidence, mode):
    plan = order(plan)
    coefficient = number(memory,derived=True)
    if not 0<=coefficient<=1 or mode not in ('preserve','lower-peak'):
        raise Stop('invalid adopted memory or mode')
    if not isinstance(evidence,str) or re.fullmatch(r'[a-f0-9]{64}',evidence) is None:
        raise Stop('invalid sample digest')
    body = {'format':'relief/edition-1','design':plan,'memory':str(coefficient),'evidence':evidence,'mode':mode}
    return {**body,'tape':seal(body)}


def verify(raw):
    schema(raw,'format','design','memory','evidence','mode','tape')
    expected = bind(raw['design'],raw['memory'],raw['evidence'],raw['mode'])
    if expected!=raw:
        raise Stop('tape content and digest disagree')
    return expected


def brief(raw):
    return {**summary(raw['design']),'evidence':raw['evidence'],'memory':raw['memory'],
            'mode':raw['mode'],'tape':raw['tape']}


def difference(a,b):
    changed = [item for item in ('design','memory','evidence','mode') if a[item]!=b[item]]
    left,right = [list(map(Q,tape['design']['depths'])) for tape in (a,b)]
    return {'same':a['tape']==b['tape'],'changed':changed,'tapes':[a['tape'],b['tape']],
            'common_depth_difference':list(map(str,(y-x for x,y in zip(left,right)))),
            'size_difference':len(right)-len(left)}


def local(tape, start, span):
    return {'tape':tape['tape'],'mode':tape['mode'],'start':start,'span':span,
            'depths':list(map(str,window(tape['design'],start,span)))}


def checksheet(tape):
    plan = tape['design']
    return {'edition':plan['edition'],'tape':tape['tape'],'schema':tape['format'],'proof':tape['evidence'],
            'stock':plan['stock'],'cover':[0,len(plan['depths'])],'instrument_cap':plan['limit'],
            'coupons':plan['coupons']}
