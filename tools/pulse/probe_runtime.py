"""Read-only native import and initial state restoration probe."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"experiments"/"gate-a"))
from pulse_adapter import NativePulseRuntime
session=NativePulseRuntime(os.environ["GAME_PULSE_INSTALL"]).open()
print("Native initial state restored:",session.source_ms)
