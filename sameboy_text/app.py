# Start the window, or run the self-tests.

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from .ui import Window


def self_test() -> None:
    try:
        import pytest
    except ImportError:
        print(
            "pytest is required for --self-test. Install it with: pip install pytest",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
    tests = Path(__file__).resolve().parent.parent / "tests"
    if not tests.is_dir():
        print(
            "Self-tests live in the source tree. Run pytest from the project folder.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    code = pytest.main(["-q", str(tests)])
    if code == 0:
        print("ok")
    raise SystemExit(code)


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return
    app = QApplication(sys.argv)
    app.setApplicationName("sameboy-text")
    app.setDesktopFileName("sameboy-text")
    window = Window()
    window.show()
    sys.exit(app.exec())
