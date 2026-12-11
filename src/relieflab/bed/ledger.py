"""Keep physical state, indexed receipts and paper motion atomic."""
from fractions import Fraction as Q
import json
from relieflab.store import Stop,encode,seal


def state(db, edition):
    row = db.execute('SELECT pos,last,product_last,blanks,entered,pulse FROM machines WHERE edition=?',(edition,)).fetchone()
    if row is None:
        raise Stop('press station has no bench certificate')
    pos,previous,product_last,blanks,entered,pulse = row
    return {'pos':pos,'last':Q(previous),'product_last':Q(product_last),'blanks':blanks,'entered':bool(entered),'pulse':pulse}


def commit(db, edition, row):
    db.execute('UPDATE machines SET pos=?,last=?,product_last=?,blanks=?,entered=?,pulse=? WHERE edition=?',
               (row['pos'],str(row['last']),str(row['product_last']),row['blanks'],row['entered'],row['pulse'],edition))


def claim(db, edition, ticket):
    return db.execute('SELECT binding,receipt FROM actions WHERE edition=? AND ticket=?',(edition,ticket)).fetchone()


def read_existing(db, event):
    previous = claim(db,event['edition'],event['ticket'])
    if previous is None:
        return None
    if previous[0]!=seal(event):
        raise Stop('ticket already recorded with different values')
    return json.loads(previous[1])


def record(db, event, receipt):
    db.execute('INSERT INTO actions(edition,ticket,binding,receipt) VALUES (?,?,?,?)',
               (event['edition'],event['ticket'],seal(event),encode(receipt)))


def history(db, edition):
    return [json.loads(row[0]) for row in db.execute(
        'SELECT receipt FROM actions WHERE edition=? ORDER BY ordinal',(edition,))]


def view(row):
    return {**row,'last':str(row['last']),'product_last':str(row['product_last'])}
