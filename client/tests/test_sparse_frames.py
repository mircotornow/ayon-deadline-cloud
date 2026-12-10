"""Unit tests ensuring sparse frame sequences are not renumbered on publish."""
from __future__ import annotations

import ast
import importlib.util
import sys
import unittest
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

CLIENT_DIR = Path(__file__).resolve().parents[1]
DATATYPES_PATH = CLIENT_DIR / "ayon_deadline_cloud" / "api" / "datatypes.py"
_spec = importlib.util.spec_from_file_location("_test_dc_datatypes", DATATYPES_PATH)
assert _spec is not None and _spec.loader is not None
_datatypes_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _datatypes_mod
_spec.loader.exec_module(_datatypes_mod)
InstanceData = _datatypes_mod.InstanceData
StandardRepresentation = _datatypes_mod.StandardRepresentation

PLUGIN_PATH = (
    CLIENT_DIR
    / "ayon_deadline_cloud"
    / "plugins"
    / "publish"
    / "create_instances_from_files.py"
)


def _load_make_collection_standard_representation():
    """Load `_make_collection_standard_representation` without AYON deps."""
    source = PLUGIN_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.FunctionDef)
            and node.name == "_make_collection_standard_representation"
        ):
            # Strip @staticmethod decorator for standalone execution
            node.decorator_list = []
            func_mod = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(func_mod)
            namespace = {
                "Path": Path,
                "StandardRepresentation": StandardRepresentation,
                "clique": SimpleNamespace(Collection=object),
            }
            exec(compile(func_mod, str(PLUGIN_PATH), "exec"), namespace)
            return namespace["_make_collection_standard_representation"]
    raise AssertionError(
        "Could not find _make_collection_standard_representation"
    )


class _FakeCollection:
    """Minimal clique.Collection stand-in for unit testing."""

    def __init__(self, files: list[str], tail: str, indexes: list[int]) -> None:
        self._files = files
        self.tail = tail
        self.indexes = indexes

    def __iter__(self):
        return iter(self._files)


class TestSparseFramePublishing(unittest.TestCase):
    """Verify sparse frames (e.g. first/middle/last) keep their frame numbers."""

    def setUp(self) -> None:
        self.make_repre = _load_make_collection_standard_representation()

    def test_sparse_sequence_omits_repre_frame_start(self) -> None:
        col = _FakeCollection(
            files=["/renders/OA.1001.exr", "/renders/OA.1050.exr", "/renders/OA.1100.exr"],
            tail=".exr",
            indexes=[1001, 1050, 1100],
        )
        repre = self.make_repre(col, Path("/renders"), "Main")
        repre_dict = asdict(repre)

        self.assertEqual(
            repre_dict["files"],
            ["OA.1001.exr", "OA.1050.exr", "OA.1100.exr"],
        )
        self.assertNotIn("frameStart", repre_dict)
        self.assertNotIn("frameEnd", repre_dict)

    def test_single_frame_remains_string_without_frame_start(self) -> None:
        col = _FakeCollection(
            files=["/renders/OA.1050.exr"],
            tail=".exr",
            indexes=[1050],
        )
        repre = self.make_repre(col, Path("/renders"), "Main")
        repre_dict = asdict(repre)

        self.assertEqual(repre_dict["files"], "OA.1050.exr")
        self.assertNotIn("frameStart", repre_dict)
        self.assertNotIn("frameEnd", repre_dict)

    def test_instance_data_supports_has_explicit_frames(self) -> None:
        inst = InstanceData(
            publish=True,
            active=True,
            label="",
            name="Main",
            productName="renderLightingMain",
            productBaseType="render",
            productType="render",
            family="render",
            families=["render", "review"],
            folderPath="/scenes/sq0060/sh0270",
            task="lighting",
            variant="Main",
            standard_representations=[],
            trait_representations=[],
            hasExplicitFrames=True,
        )
        self.assertTrue(asdict(inst)["hasExplicitFrames"])

    def test_handle_collections_sets_has_explicit_frames_for_non_contiguous(self) -> None:
        source = PLUGIN_PATH.read_text(encoding="utf-8")
        self.assertIn("not col.is_contiguous()", source)
        self.assertIn("hasExplicitFrames=has_explicit_frames", source)


if __name__ == "__main__":
    unittest.main()
