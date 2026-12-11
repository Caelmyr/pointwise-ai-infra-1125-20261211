from relieflab.drill.fixtures import EDITION,pattern
from relieflab.store import Stop
from tests.support import BenchCase


class TestPattern(BenchCase):
    def book(self, values=None):
        room = self.drill.readings.patterns
        room.create(pattern(values))
        return room

    def test_design_revision_idempotent(self):
        room = self.book()
        spec = pattern()
        spec['coupons'].reverse()
        self.assertEqual(room.create(spec)['state'],'replayed')
        self.assertEqual(room.catalog()[0]['positions'],3)
        with self.assertRaisesRegex(Stop,'different content'):
            room.create(pattern([1,2]))

    def test_window_preserves_physical_position(self):
        room = self.book(['3/2',3,'7/2',1])
        view = room.window(EDITION,1,2)
        self.assertEqual((view['depths'],view['depth_sum'],view['largest_rise']),(['3','7/2'],'13/2','1/2'))
        self.assertEqual(room.reference(EDITION,[3,0])['targets'][1],{'position':0,'depth':'3/2'})
        with self.assertRaisesRegex(Stop,'listed twice'):
            room.reference(EDITION,[1,1])

    def test_design_masks_are_not_zeros(self):
        room = self.book([0,3,0,2,3])
        self.assertEqual(room.design_flags(EDITION)['zero_marks'],[0,2])
        self.assertEqual(room.contours(EDITION,2)['runs'],[[1,2],[3,5]])
        self.assertEqual(room.repeated_depths(EDITION)['repeated'],[
            {'depth':'0','positions':[0,2]},{'depth':'3','positions':[1,4]}])

    def test_bounds_apply_to_physical_length(self):
        room = self.book()
        with self.assertRaisesRegex(Stop,'exceeds physical design'):
            room.window(EDITION,1,3)
        self.assertEqual([row['stop'] for row in room.segment_map(EDITION,2)['windows']],[2,3])

    def test_stock_and_comparison_inventory(self):
        room = self.book()
        room.create(pattern([3,2,2,1],edition='other'))
        self.assertEqual(room.stock_sheet('cotton')['positions'],7)
        self.assertEqual(room.depth_change(EDITION,'other')['max_absolute_shift'],'2')
        self.assertEqual(room.compare(EDITION,'other')['extra'],[3])
        self.assertEqual(room.sample_sheet(EDITION)['measurement_labels'],[(1,'far'),(2,'near')])

    def test_scaled_preview_cannot_replace_design(self):
        room = self.book()
        view = room.scale_preview(EDITION,'3/2')
        self.assertEqual((view['depths'],view['above_direct_drive']),(['9/2','6','3'],2))
        self.assertEqual(room.get(EDITION)['depths'],['3','4','2'])

    def test_bad_depth_or_unidentified_material(self):
        with self.assertRaisesRegex(Stop,'nonnegative'):
            self.drill.readings.patterns.create(pattern([1,-1]))
        with self.assertRaisesRegex(Stop,'workshop label'):
            self.drill.readings.patterns.create(dict(pattern(),stock='no/no'))
        self.assertEqual(self.drill.readings.patterns.catalog(),[])
