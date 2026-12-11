"""Command-line operations for a relief edition and independent press station."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from relieflab.bed.service import Bed
from relieflab.drive.service import Drive
from relieflab.drill.service import Drill
from relieflab.edition.service import Editions
from relieflab.estimate.service import Estimate
from relieflab.http import serve
from relieflab.pattern.service import Patterns
from relieflab.readings.service import Readings
from relieflab.store import Stop,document,encode


TASKS = {
    'pattern':(Patterns,'create','[file]'), 'design':(Patterns,'show','edition'),
    'designs':(Patterns,'catalog',''), 'depths':(Patterns,'window','edition :start :length'),
    'compare-designs':(Patterns,'compare','earlier later'), 'sample-sheet':(Patterns,'sample_sheet','edition'),
    'stock':(Patterns,'stock_sheet','stock'), 'segments':(Patterns,'segment_map','edition :stride'),
    'flags':(Patterns,'design_flags','edition'), 'repeated-depths':(Patterns,'repeated_depths','edition'),
    'contours':(Patterns,'contours','edition threshold'), 'depth-change':(Patterns,'depth_change','first second'),
    'scale-preview':(Patterns,'scale_preview','edition ratio'), 'references':(Patterns,'reference','edition [file]'),
    'receive':(Readings,'accept','edition [file]'), 'samples':(Readings,'evidence','edition'),
    'fragments':(Readings,'list','edition'), 'trace':(Readings,'origin','edition coupon'),
    'remeasure':(Readings,'needed','edition'), 'without':(Readings,'without','edition fragment'),
    'overlap':(Readings,'overlap','edition first second'), 'compare-samples':(Readings,'comparison','first second'), 'claim-totals':(Readings,'claim_totals','edition'),
    'resolution':(Readings,'resolution','edition'), 'foreign-check':(Readings,'foreign_check','edition filename'),
    'revision-histogram':(Readings,'revision_histogram','edition'), 'latest-sources':(Readings,'latest_sources','edition'), 'fit':(Estimate,'fit','edition'),
    'entry-support':(Estimate,'support_by_previous','edition'), 'fit-proof':(Estimate,'proof','edition'), 'residuals':(Estimate,'residual','edition'), 'grouped':(Estimate,'grouped','edition'),
    'omission':(Estimate,'omission','edition'), 'forecast':(Estimate,'forecast','edition prior effort'),
    'subset-model':(Estimate,'compare','edition [file]'), 'measurement-spans':(Estimate,'spans','edition'),
    'compare-coefficients':(Estimate,'compare_certificates','first second'), 'series-forecast':(Estimate,'per_force','edition [file]'),
    'measure-required':(Estimate,'rejected_candidates','edition'), 'issue':(Editions,'issue','edition mode'), 'install':(Editions,'install','[file]'),
    'tape':(Editions,'info','edition'), 'export':(Editions,'export','edition filename'),
    'compare-tapes':(Editions,'compare','edition filename'), 'tape-window':(Editions,'window','edition :start :span'),
    'intake':(Editions,'intake','filename'), 'register':(Editions,'register',''),
    'check-latest':(Editions,'check_latest','edition'), 'checksheet':(Editions,'checksheet','edition'),
    'total-depth':(Editions,'depths','edition'), 'received-file':(Editions,'two_room_receipt','edition filename'), 'confirms':(Editions,'confirms','edition [file]'),
    'tape-due':(Editions,'due',''), 'export-checklist':(Editions,'export_checklist','edition'),
    'compare-segments':(Editions,'compare_segments','edition :left :right :width'),
    'preview':(Drive,'dry_run','edition :start :span entry'), 'compare-entry':(Drive,'compare','edition :start :span entry'),
    'contact':(Drive,'contact','edition :start :span entry witness'), 'shape':(Drive,'shape','edition entry effort'),
    'simulate':(Drive,'simulate','edition [file]'), 'clearance':(Drive,'clearance','edition :start :span entry'),
    'length-check':(Drive,'length_check','edition entry :width'),
    'compare-contact':(Drive,'compare_contacts','edition :start :span entry first second'), 'mount':(Bed,'mount','[file]'), 'witness':(Bed,'witness','[file]'), 'press':(Bed,'press','[file]'),
    'bed':(Bed,'status','edition'), 'receipt':(Bed,'receipt','edition ticket'),
    'marks':(Bed,'marks','edition'), 'witness-strip':(Bed,'witness_strip','edition'), 'totals':(Bed,'totals','edition'),
    'history':(Bed,'history','edition'), 'certificate':(Bed,'witness_record','edition'),
}
DRILLS = {'demo':'demo','fault-replay':'fault','reorder-demo':'reorder','witness-demo':'witness',
          'workstation-demo':'workstation','bench':'bench','total-demo':'total','parcel-demo':'parcel_demo','witness-replay':'replay_witness','segment-demo':'segment_demo',
          'shift':'shift','shift-proofs':'shift_proofs'}


def convert(option):
    return option.strip('[]:')


def arguments(raw):
    parser = argparse.ArgumentParser(description='Batch relief printing and contact readback')
    parser.add_argument('--home',type=Path,default=Path('work'))
    actions = parser.add_subparsers(dest='action',required=True)
    for command,(_,_,spec) in TASKS.items():
        row = actions.add_parser(command)
        for option in spec.split():
            row.add_argument(convert(option),type=int if option.startswith(':') else str)
    listener = actions.add_parser('serve')
    listener.add_argument('--listen',default='127.0.0.1')
    listener.add_argument('--port',default=23010,type=int)
    for command in DRILLS:
        line = actions.add_parser(command)
        if command=='bench':
            line.add_argument('--count',default=40,type=int)
    return parser.parse_args(raw)


def main(raw=None):
    opts = arguments(raw)
    try:
        if opts.action=='serve':
            serve(opts.home,opts.listen,opts.port)
            return 0
        if opts.action in TASKS:
            component,method,spec = TASKS[opts.action]
            inputs = [getattr(opts,convert(field)) for field in spec.split()]
            values = [document(value) if field.startswith('[') else value for field,value in zip(spec.split(),inputs)]
            reply = getattr(component(opts.home),method)(*values)
        else:
            with TemporaryDirectory(prefix='relief-drill-') as directory:
                params = [opts.count] if opts.action=='bench' else []
                reply = getattr(Drill(directory),DRILLS[opts.action])(*params)
        print(encode(reply))
        return 0
    except (Stop,OSError) as defect:
        print(encode({'error':str(defect)}),file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
