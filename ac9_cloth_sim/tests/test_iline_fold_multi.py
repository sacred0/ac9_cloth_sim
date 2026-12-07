# SPDX-License-Identifier: GPL-3.0-or-later
"""AC9 Internal Line: Fold Angle and Direction set every picked internal line (Shift+click), not only the one the Tool
tab shows. A new angle keeps each line's direction (a flat line becomes Mountain); a direction keeps each line's angle
(a flat line folds by the Tool tab's line's angle). One line picked alone behaves as before. Lines picked with Whole Pieces and spans picked
with Edit Pieces both count.

Run: blender -b --factory-startup --python tests/test_iline_fold_multi.py -- <folder holding ac9_cloth_sim>
"""
import sys
import unittest

import bpy

args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import ac9_cloth_sim as A
from ac9_cloth_sim import draft_tool as DT, pattern_view as PV, store as ST
from ac9_cloth_sim.core import draft as DR, spec as S
A.register()

XS = (50, 100, 150, 200, 250)       # five vertical lines across a 300 x 200 mm piece, like a pleated panel's


class Layout:
    """Records the labels draw_internal_tab draws."""
    def __init__(self, out):
        self.out = out

    def __getattr__(self, name):            # column / row / prop / operator / panel ...
        if name == 'panel':
            return lambda *a, **k: (Layout(self.out), None)
        return lambda *a, **k: Layout(self.out)

    def label(self, text='', **_k):
        self.out.append(text)


class InternalFoldMulti(unittest.TestCase):
    def setUp(self):
        self.ctx = bpy.context
        sp = S.new_spec('Pleats')
        self.piece = DR.add_polygon(sp, [[0, 0], [300, 0], [300, 200], [0, 200]], name='Panel')
        self.lines = [DR.add_internal(sp, self.piece, [[x, 0], [x, 200]], mirror=False) for x in XS]
        self.text = ST.new_text(self.ctx, 'Pleats')
        ST.put(self.ctx, sp)
        PV.rebuild(self.ctx, sp, ST.get(self.ctx)[1], switch_document=True)

    def tearDown(self):
        DT.select_internal(self.ctx)
        coll = bpy.data.collections.get(PV.COLL_NAME)
        for ob in list(coll.objects) if coll is not None else []:
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.texts.remove(self.text)
        ST.invalidate()

    def pick(self, *indices):
        # Whole Pieces picks whole lines; Edit Pieces picks the clicked span of each (EditPiecesPick below)
        DT.select_internal(self.ctx)
        for k, i in enumerate(indices):
            DT.select_internal(self.ctx, self.piece, self.lines[i], extend=k > 0)

    def degs(self):
        folds = {f['line']: f['deg'] for f in ST.get(self.ctx)[0].get('folds', []) if f.get('piece') == self.piece}
        return [float(folds.get(lid, 0.0)) for lid in self.lines]

    def test_angle_sets_every_picked_line(self):
        self.pick(0, 1, 2, 3)
        self.ctx.scene.ac9_iline_fold_angle = 180.0
        self.assertEqual(self.degs(), [180.0, 180.0, 180.0, 180.0, 0.0])

    def test_direction_sets_every_picked_line(self):
        # knife pleats: all folded, then every other line made a valley
        self.pick(0, 1, 2, 3, 4)
        self.ctx.scene.ac9_iline_fold_angle = 180.0
        self.pick(1, 3)
        self.ctx.scene.ac9_iline_fold_dir = 'OUT'
        self.assertEqual(self.degs(), [180.0, -180.0, 180.0, -180.0, 180.0])

    def test_angle_keeps_each_direction(self):
        self.pick(0, 1, 2, 3, 4)
        self.ctx.scene.ac9_iline_fold_angle = 180.0
        self.pick(1, 3)
        self.ctx.scene.ac9_iline_fold_dir = 'OUT'
        self.pick(0, 1, 2, 3, 4)
        self.ctx.scene.ac9_iline_fold_angle = 150.0
        self.assertEqual(self.degs(), [150.0, -150.0, 150.0, -150.0, 150.0])

    def test_direction_folds_a_flat_line(self):
        self.pick(0)
        self.ctx.scene.ac9_iline_fold_angle = 90.0
        self.pick(1, 0)                         # the Tool tab shows the folded line (picked last)
        self.ctx.scene.ac9_iline_fold_dir = 'OUT'
        self.assertEqual(self.degs(), [-90.0, -90.0, 0.0, 0.0, 0.0])

    def test_typing_the_shown_angle_sets_the_others(self):
        # Blender drops a typed value equal to the one the field read: with mixed angles the field reads a hair off
        # the shown line's angle (the same number at the field's precision), so typing it still reaches the others
        self.pick(0)
        self.ctx.scene.ac9_iline_fold_angle = 180.0
        self.pick(1, 2, 0)
        shown = self.ctx.scene.ac9_iline_fold_angle
        self.assertNotEqual(shown, 180.0)
        self.assertEqual(round(shown, 1), 180.0)
        self.ctx.scene.ac9_iline_fold_angle = 180.0
        self.assertEqual(self.degs(), [180.0, 180.0, 180.0, 0.0, 0.0])
        self.assertEqual(self.ctx.scene.ac9_iline_fold_angle, 180.0)      # all the same now: read exactly

    def test_one_line_alone_as_before(self):
        self.pick(2)
        self.ctx.scene.ac9_iline_fold_angle = 45.0
        self.assertEqual(self.degs(), [0.0, 0.0, 45.0, 0.0, 0.0])
        self.ctx.scene.ac9_iline_fold_dir = 'OUT'
        self.assertEqual(self.degs(), [0.0, 0.0, -45.0, 0.0, 0.0])

    def test_panel_says_how_many_lines(self):
        hint = DT.tx("{0} lines picked: Fold Angle and Direction set them all", 3)
        self.pick(0, 1, 2)
        out = []
        DT.draw_internal_tab(Layout(out), self.ctx)
        self.assertIn(hint, out)
        self.pick(0)
        out = []
        DT.draw_internal_tab(Layout(out), self.ctx)
        self.assertFalse(any('lines picked' in t for t in out))


class EditPiecesPick(InternalFoldMulti):
    """The same, with the lines picked as Edit Pieces picks them: Shift+click on a line picks its span."""
    def pick(self, *indices):
        DT.select_internal(self.ctx)
        spec = ST.get(self.ctx)[0]
        for k, i in enumerate(indices):
            DT.select_span(self.ctx, spec, self.piece, self.lines[i], 0, extend=k > 0)


loader = unittest.defaultTestLoader
suite = unittest.TestSuite([loader.loadTestsFromTestCase(InternalFoldMulti), loader.loadTestsFromTestCase(EditPiecesPick)])
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful():
    raise RuntimeError('Internal line fold multi-edit failed')
