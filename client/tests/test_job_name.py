"""Unit tests for Deadline Cloud job name formatting with AYON sequence folder."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Callable

COLLECTOR_PATH = (
    Path(__file__).resolve().parents[1]
    / "ayon_deadline_cloud"
    / "plugins"
    / "publish"
    / "collect_deadline_cloud_job_data.py"
)


def _load_format_job_name() -> Callable[[str, str], str]:
    """Load `CollectDeadlineCloudJobData._format_job_name` without AYON deps."""
    source = COLLECTOR_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_format_job_name":
            func_mod = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(func_mod)
            namespace: dict[str, object] = {}
            exec(compile(func_mod, str(COLLECTOR_PATH), "exec"), namespace)
            return namespace["_format_job_name"]  # type: ignore[return-value]
    raise AssertionError("Could not find _format_job_name")


class TestFormatJobName(unittest.TestCase):
    """Verify containing AYON folder (sequence) is prefixed to job names."""

    def setUp(self) -> None:
        self.format_job_name = _load_format_job_name()

    def test_prefixes_sequence_from_shot_folder_path(self) -> None:
        self.assertEqual(
            self.format_job_name(
                "EPI_sh0270_lighting_v001.ma",
                "/scenes/sq0060/sh0270",
            ),
            "sq0060 - EPI_sh0270_lighting_v001.ma",
        )

    def test_prefixes_postviz_sequence(self) -> None:
        self.assertEqual(
            self.format_job_name(
                "EPI_sh0000_lighting_v001.ma",
                "/scenes/postviz_sq0130/sh0000",
            ),
            "postviz_sq0130 - EPI_sh0000_lighting_v001.ma",
        )

    def test_does_not_duplicate_when_already_present(self) -> None:
        self.assertEqual(
            self.format_job_name(
                "sq0080EPI_sh0280_lighting_v002.ma",
                "/scenes/sq0080/sh0280",
            ),
            "sq0080EPI_sh0280_lighting_v002.ma",
        )

    def test_handles_missing_or_shallow_folder_path(self) -> None:
        self.assertEqual(
            self.format_job_name("EPI_sh0270_lighting_v001.ma", ""),
            "EPI_sh0270_lighting_v001.ma",
        )
        self.assertEqual(
            self.format_job_name("EPI_sh0270_lighting_v001.ma", "/sh0270"),
            "EPI_sh0270_lighting_v001.ma",
        )

    def test_caps_job_name_at_128_chars(self) -> None:
        long_name = "a" * 140 + ".ma"
        result = self.format_job_name(long_name, "/scenes/sq0060/sh0270")
        self.assertEqual(len(result), 128)
        self.assertTrue(result.startswith("sq0060 - "))


if __name__ == "__main__":
    unittest.main()
