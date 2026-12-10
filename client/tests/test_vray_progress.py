"""Unit tests for the embedded V-Ray Standalone progress wrapper script."""
from __future__ import annotations

import ast
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SUBMITTER_PATH = (
    Path(__file__).resolve().parents[1]
    / "ayon_deadline_cloud"
    / "maya"
    / "src"
    / "deadline"
    / "maya_submitter"
    / "maya_render_submitter.py"
)

ADAPTOR_PATH = (
    Path(__file__).resolve().parents[1]
    / "ayon_deadline_cloud"
    / "maya"
    / "src"
    / "deadline"
    / "maya_adaptor"
    / "MayaAdaptor"
    / "adaptor.py"
)


def _extract_progress_script() -> str:
    """Extract the embedded `progress_python_script` string via AST."""
    tree = ast.parse(SUBMITTER_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "progress_python_script"
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                ):
                    return node.value.value
    raise AssertionError(
        "Could not find progress_python_script in maya_render_submitter.py"
    )


class TestVRayProgressScript(unittest.TestCase):
    """Verify run_vray_with_progress.py emits accurate OpenJD progress/status."""

    def setUp(self) -> None:
        self.progress_script = _extract_progress_script()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.script_file = self.root / "run_vray_with_progress.py"
        self.script_file.write_text(self.progress_script, encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_with_fake_vray(
        self,
        fake_vray_code: str,
    ) -> subprocess.CompletedProcess[str]:
        fake_vray = self.root / "fake_vray.py"
        fake_vray.write_text(fake_vray_code, encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                "-u",
                str(self.script_file),
                sys.executable,
                "-u",
                str(fake_vray),
            ],
            capture_output=True,
            text=True,
        )

    @staticmethod
    def _extract_openjd(stdout: str) -> tuple[list[str], list[str]]:
        progress = [
            line.split("openjd_progress: ", 1)[1]
            for line in stdout.splitlines()
            if line.startswith("openjd_progress: ")
        ]
        status = [
            line.split("openjd_status: ", 1)[1]
            for line in stdout.splitlines()
            if line.startswith("openjd_status: ")
        ]
        return progress, status

    def test_full_render_and_denoising_progress(self) -> None:
        fake_code = """
lines = [
    "[2026/Dec/10|02:40:01] [4000 MB]   Preparing ray server...:  50.00% [ 0h  0m  0.5s] [ 0h  0m  0.5s est]",
    "[2026/Dec/10|02:40:02] [4000 MB]   Preparing ray server...: 100.00% [ 0h  0m  1.0s] [ 0h  0m  0.0s est]",
    "[2026/Dec/10|02:40:05] [8000 MB]   Building light cache...:  25.00% [ 0h  0m  2.0s] [ 0h  0m  6.0s est]",
    "[2026/Dec/10|02:40:10] [8000 MB]   Building light cache...: 100.00% [ 0h  0m  8.0s] [ 0h  0m  0.0s est]",
    "[2026/Dec/10|02:40:12] [16708 MB]   Rendering image...:  0.00% [ 0h  0m  0.2s] [ 0h  0m  0.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:40:13] [16708 MB]   Rendering image...:  0.00% [ 0h  0m  0.4s] [ 0h  0m  0.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:41:00] [16708 MB]   Rendering image...: 12.34% [ 0h  1m  0.0s] [ 0h  7m  5.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:41:01] [16708 MB]   Rendering image...: 12.50% [ 0h  1m  1.0s] [ 0h  7m  4.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:45:00] [16708 MB]   Rendering image...: 50.00% [ 0h  5m  0.0s] [ 0h  5m  0.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:50:40] [16708 MB]   Rendering image...: 99.50% [ 0h 10m 20.0s] [ 0h  0m  3.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:50:46] [16708 MB] Rendering image...: done [ 0h 10m 25.0s]",
    "[2026/Dec/10|02:51:18] [16708 MB]   Denoising 16 render elements based on RGB color:  0.00% [ 0h  0m 31.3s] [ 0h  0m  0.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:19] [16708 MB]   Denoising 16 render elements based on RGB color:  0.00% [ 0h  0m 31.5s] [ 0h  0m  0.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:22] [16708 MB]   Denoising 16 render elements based on RGB color:  6.19% [ 0h  0m 35.1s] [ 0h  8m 51.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:22] [16708 MB]   Denoising 16 render elements based on RGB color:  6.19% [ 0h  0m 35.3s] [ 0h  8m 54.0s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:23] [16708 MB]   Denoising 16 render elements based on RGB color: 18.58% [ 0h  0m 36.3s] [ 0h  2m 38.9s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:24] [16708 MB]   Denoising 16 render elements based on RGB color: 86.71% [ 0h  0m 36.5s] [ 0h  0m  5.6s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:24] [16708 MB]   Denoising 16 render elements based on RGB color: 99.09% [ 0h  0m 36.7s] [ 0h  0m  0.3s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:24] [16708 MB]   Denoising 16 render elements based on RGB color: 99.09% [ 0h  0m 36.9s] [ 0h  0m  0.3s est] [246 MB resman] [0 MB texman]",
    "[2026/Dec/10|02:51:25] [16708 MB] Denoising 16 render elements based on RGB color: done [ 0h  0m 37.7s]",
    "[2026/Dec/10|02:51:25] [16708 MB] Number of raycasts: 996852371 (429.18 per pixel)",
    "[2026/Dec/10|02:51:25] [15188 MB] Frame took 703.99 s.",
]
for l in lines:
    print(l, flush=True)
"""
        proc = self._run_with_fake_vray(fake_code)
        self.assertEqual(proc.returncode, 0, proc.stderr)

        progress, status = self._extract_openjd(proc.stdout)

        # Progress must be strictly monotonic and never spike to 100 during setup
        numeric_progress = [float(p) for p in progress]
        self.assertEqual(numeric_progress, sorted(numeric_progress))
        self.assertEqual(len(numeric_progress), len(set(numeric_progress)))
        self.assertEqual(progress[0], "0")
        self.assertIn("12.3", progress)
        self.assertIn("50", progress)
        self.assertIn("99", progress)
        self.assertIn("99.8", progress)
        self.assertEqual(progress[-1], "100")

        # Duplicate 6.19% denoising lines with changing est must not spam status
        denoise_6_statuses = [s for s in status if "6.2%" in s]
        self.assertEqual(len(denoise_6_statuses), 1)
        self.assertIn("Building light cache: 25% (est 0h 0m 6.0s)", status)
        self.assertIn("Rendering image: 50% (est 0h 5m 0.0s)", status)
        self.assertIn(
            "Denoising 16 render elements based on RGB color: 86.7% (est 0h 0m 5.6s)",
            status,
        )
        self.assertEqual(status[-1], "Render complete")

        # Original V-Ray output must be preserved verbatim
        self.assertIn("Frame took 703.99 s.", proc.stdout)
        self.assertIn("Number of raycasts: 996852371", proc.stdout)

    def test_denoising_only_drives_progress_directly(self) -> None:
        fake_code = """
for l in [
    "[2026/Dec/10|02:51:22] [16708 MB]   Denoising 16 render elements based on RGB color:  6.19% [ 0h  0m 35.1s] [ 0h  8m 51.0s est]",
    "[2026/Dec/10|02:51:23] [16708 MB]   Denoising 16 render elements based on RGB color: 18.58% [ 0h  0m 36.3s] [ 0h  2m 38.9s est]",
    "[2026/Dec/10|02:51:24] [16708 MB]   Denoising 16 render elements based on RGB color: 86.71% [ 0h  0m 36.5s] [ 0h  0m  5.6s est]",
    "[2026/Dec/10|02:51:24] [16708 MB]   Denoising 16 render elements based on RGB color: 99.09% [ 0h  0m 36.7s] [ 0h  0m  0.3s est]",
]:
    print(l, flush=True)
"""
        proc = self._run_with_fake_vray(fake_code)
        self.assertEqual(proc.returncode, 0)
        progress, _ = self._extract_openjd(proc.stdout)
        self.assertEqual(progress, ["0", "6.2", "18.6", "86.7", "99", "100"])

    def test_carriage_return_progress_lines(self) -> None:
        fake_code = """
import sys
sys.stdout.write("[2026/Dec/10|02:41:00] Rendering image...: 25.00% [ 0h 0m 10.0s]\\r")
sys.stdout.write("[2026/Dec/10|02:42:00] Rendering image...: 75.50% [ 0h 0m 30.0s]\\r")
sys.stdout.flush()
"""
        proc = self._run_with_fake_vray(fake_code)
        self.assertEqual(proc.returncode, 0)
        progress, _ = self._extract_openjd(proc.stdout)
        self.assertEqual(progress, ["0", "25", "75.5", "100"])

    def test_nonzero_exit_code_preserved_without_100_progress(self) -> None:
        fake_code = """
import sys
print("[2026/Dec/10|02:41:00] Rendering image...: 33.00% [ 0h 0m 10.0s]", flush=True)
print("error: Could not obtain a license", file=sys.stderr, flush=True)
sys.exit(42)
"""
        proc = self._run_with_fake_vray(fake_code)
        self.assertEqual(proc.returncode, 42)
        progress, _ = self._extract_openjd(proc.stdout)
        self.assertEqual(progress, ["0", "33"])
        self.assertNotIn("100", progress)
        self.assertIn("Could not obtain a license", proc.stdout)

    def test_sigterm_forwarded_to_child(self) -> None:
        marker = self.root / "got_sigterm.txt"
        fake_code = f"""
import signal, sys, time
def handle(sig, _):
    open({str(marker)!r}, "w").write("terminated")
    sys.exit(143)
signal.signal(signal.SIGTERM, handle)
print("[2026/Dec/10|02:41:00] Rendering image...: 10.00% [ 0h 0m 5.0s]", flush=True)
time.sleep(30)
"""
        fake_vray = self.root / "fake_vray_sig.py"
        fake_vray.write_text(fake_code, encoding="utf-8")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(self.script_file),
                sys.executable,
                "-u",
                str(fake_vray),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            assert proc.stdout is not None
            # Wait until child has started and emitted its first progress line
            deadline = time.time() + 5.0
            while time.time() < deadline:
                line = proc.stdout.readline()
                if "openjd_progress: 10" in line:
                    break
            proc.send_signal(signal.SIGTERM)
            rc = proc.wait(timeout=5.0)
        finally:
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        self.assertEqual(rc, 143)
        self.assertTrue(marker.is_file())

    def test_maya_adaptor_vray_regex_matches(self) -> None:
        source = ADAPTOR_PATH.read_text(encoding="utf-8")
        pattern = r"Rendering image.*?:\s*([0-9]+)(?:\.[0-9]+)?%"
        self.assertIn(pattern, source)
        compiled = re.compile(pattern)
        m = compiled.search(
            "[2026/Dec/10|02:41:00] [16708 MB]   Rendering image...: 42.75% [ 0h 1m 0.0s]"
        )
        self.assertIsNotNone(m)
        assert m is not None
        self.assertEqual(m.group(1), "42")


if __name__ == "__main__":
    unittest.main()
