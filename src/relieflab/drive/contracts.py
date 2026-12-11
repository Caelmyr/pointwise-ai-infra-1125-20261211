"""Continuous driver bounds and the simulation of real contact marks."""
from fractions import Fraction as Q
from relieflab.store import Stop,count,name,number,schema


def product(raw):
    schema(raw,'edition','ticket','start','span')
    return {'kind':'product','edition':name(raw['edition']),'ticket':name(raw['ticket']),
            'start':count(raw['start']),'span':count(raw['span'],1)}


def coupon(raw):
    schema(raw,'edition','ticket','effort')
    effort = number(raw['effort'])
    if effort<0:
        raise Stop('witness effort cannot be negative')
    return {'kind':'witness','edition':name(raw['edition']),'ticket':name(raw['ticket']),'effort':str(effort)}


def press_mark(witness, previous, current):
    return current + Q(witness)*previous


def contact_map(previous, efforts, witness):
    pairs = zip([previous,*efforts],efforts)
    return [press_mark(witness,left,right) for left,right in pairs]


def command_depths(values):
    return list(map(str,values))
