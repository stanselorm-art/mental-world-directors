"""Input-boundary tests for optional 3D plates; actual renders are separate evidence."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

EXAMPLE = Path(__file__).resolve().parents[3] / 'examples/documentary-grade-demo'
SPEC = importlib.util.spec_from_file_location('demo_blender_plates', EXAMPLE / 'blender_plates.py')
plates = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plates)


def metadata():
    return {'heroes': [{'shot_id': f'S{i + 1:02}', 'motif': motif, 'size': [1920, 1080],
                        'bbox': [150, 200, 800, 900], 'anchor': [475, 550]}
                       for i, motif in enumerate(plates.MOTIFS)]}


class BlenderPlateInputs(unittest.TestCase):
    def test_all_authored_motifs_have_exact_canvas_bounds(self):
        value = metadata()
        result = plates._metadata(Path('.'), value)
        self.assertEqual(len(result), 12)
        self.assertEqual(result[7]['motif'], 'converging_record')
        self.assertEqual(result[8]['motif'], 'shared_record')

    def test_malformed_bbox_order_and_filename_cannot_escape_project(self):
        for box in ([0, 0, 0, 1], [-10, 0, -1, 3], [0, 0, 1000000, 1080], [True, 0, 2, 3], [0, .1, 2, 3]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                plates.safe_box(box)
        for field, value in [('shot_id', '../escape'), ('motif', 'invented'), ('size', [960, 540])]:
            broken = metadata(); broken['heroes'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                plates._metadata(Path('.'), broken)

    def test_authored_overscan_keeps_the_original_hero_extent(self):
        clock = [840, -55, 2060, 1165]
        self.assertEqual(plates.safe_box(clock), clock)
        crop = plates.Image.new('RGBA', (1220, 1220), (230, 220, 200, 255))
        canvas = plates.Image.new('RGBA', (1920, 1080))
        canvas.alpha_composite(crop, (840, -55))
        self.assertEqual(canvas.getbbox(), (840, 0, 1920, 1080))

    def test_wrong_plan_fails_before_any_blender_invocation(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(plates, 'discover_blender') as discover:
            with self.assertRaisesRegex(ValueError, 'exact demo shot plan'):
                plates.build_plates(root, {'shots': [{'id': 'another-film'}]}, art_metadata=metadata())
            discover.assert_not_called()
            self.assertEqual(list(Path(root).iterdir()), [])

    def test_missing_compatible_blender_does_not_create_outputs(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(plates, 'discover_blender', return_value=[]):
            plan = {'shots': [{'id': row['shot_id']} for row in metadata()['heroes']]}
            with self.assertRaisesRegex(ValueError, 'use Tier B'):
                plates.build_plates(root, plan, art_metadata=metadata())
            self.assertEqual(list(Path(root).iterdir()), [])

    def test_atomic_writer_does_not_follow_predictable_temporary_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root).resolve()
            outside = root / 'unrelated.txt'; outside.write_text('preserve me')
            link = root / 'record.json.tmp'
            try:
                link.symlink_to(outside)
            except OSError as exc:
                self.skipTest('OS cannot create the symlink fixture: ' + str(exc))
            target = root / 'record.json'
            plates.save(target, {'verified': False})
            self.assertEqual(outside.read_text(), 'preserve me')
            self.assertTrue(link.is_symlink())
            self.assertFalse(target.is_symlink())
            self.assertEqual(json.loads(target.read_text()), {'verified': False})
            target.unlink(); target.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'Symlink'):
                plates.save(target, {'must_not_write': True})
            self.assertEqual(outside.read_text(), 'preserve me')

    def test_incomplete_artifact_inventory_cannot_claim_completed_plates(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root).resolve()
            plan = {'shots': [{'id': row['shot_id']} for row in metadata()['heroes']]}
            status = {'available': True, 'path': '/fixture/blender', 'version_tuple': [4, 3, 2]}
            with mock.patch.object(plates, 'discover_blender', return_value=['/fixture/blender']), \
                 mock.patch.object(plates, 'tool_status', return_value=status), \
                 mock.patch.object(plates.subprocess, 'run', side_effect=RuntimeError('intentional worker stop')):
                with self.assertRaisesRegex(RuntimeError, 'intentional worker stop'):
                    plates.build_plates(root, plan, art_metadata=metadata())
            checkpoint = root / 'assets/plates-3d/checkpoint.json'
            value = json.loads(checkpoint.read_text())
            value['plates'] = [{'shot_id': row['shot_id'], 'artifacts': []} for row in metadata()['heroes']]
            plates.save(checkpoint, value)
            with mock.patch.object(plates, 'discover_blender', return_value=['/fixture/blender']), \
                 mock.patch.object(plates, 'tool_status', return_value=status), \
                 mock.patch.object(plates.subprocess, 'run') as worker:
                with self.assertRaisesRegex(ValueError, 'Malformed completed 3D plate'):
                    plates.build_plates(root, plan, art_metadata=metadata())
                worker.assert_not_called()
            self.assertFalse((checkpoint.parent / 'plates.json').exists())

    def test_mutated_prepared_texture_stops_before_a_worker(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root).resolve()
            plan = {'shots': [{'id': row['shot_id']} for row in metadata()['heroes']]}
            status = {'available': True, 'path': '/fixture/blender', 'version_tuple': [4, 3, 2]}
            with mock.patch.object(plates, 'discover_blender', return_value=['/fixture/blender']), \
                 mock.patch.object(plates, 'tool_status', return_value=status), \
                 mock.patch.object(plates.subprocess, 'run', side_effect=RuntimeError('intentional worker stop')):
                with self.assertRaises(RuntimeError):
                    plates.build_plates(root, plan, art_metadata=metadata())
            texture = root / 'assets/plates-3d/prepared-paper.png'
            # A PNG can retain its pixels yet have different protected bytes.
            with plates.Image.open(texture) as image:
                image.save(texture.with_name('replacement.png'), compress_level=0)
            texture.with_name('replacement.png').replace(texture)
            with mock.patch.object(plates, 'discover_blender', return_value=['/fixture/blender']), \
                 mock.patch.object(plates, 'tool_status', return_value=status), \
                 mock.patch.object(plates.subprocess, 'run') as worker:
                with self.assertRaisesRegex(ValueError, 'texture bytes changed'):
                    plates.build_plates(root, plan, art_metadata=metadata())
                worker.assert_not_called()


if __name__ == '__main__':
    unittest.main()
