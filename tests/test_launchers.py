"""Check that release archives include the launchers."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_launchers_present(self) -> None:
        for name in ("install.bat", "run.bat", "run_dry_run.bat", "install.sh", "run.sh"):
            with self.subTest(name=name):
                path = ROOT / name
                self.assertTrue(path.is_file())
                self.assertTrue(path.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    unittest.main()
