"""The bundled GPT-Q set is shared with the MCP panel."""
import os
from pathlib import Path

from PySide6.QtGui import QPixmap

POSES = ("idle", "eat", "wait", "grin", "xd")
DEFAULT_SKIN = Path(__file__).resolve().parent / "plugins" / "codex-observer" / "assets" / "gpt-q"


def load_frames(*, custom=True):
    folders = [DEFAULT_SKIN]
    if custom and os.environ.get("LOCALAPPDATA"):
        folders.insert(0, Path(os.environ["LOCALAPPDATA"]) / "CodexObserver" / "skins" / "gpt-q")
    for folder in folders:
        frames = [QPixmap(str(folder / (pose+".webp"))) for pose in POSES]
        if all(not frame.isNull() for frame in frames):
            return frames
    raise RuntimeError("内置龙娘表情缺失，请检查 plugins/codex-observer/assets/gpt-q")
