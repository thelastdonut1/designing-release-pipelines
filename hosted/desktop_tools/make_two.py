"""A good installer and one that refuses, for waiting.ps1.   python make_two.py inno|nsis folder"""
import importlib, shutil, sys
from pathlib import Path

tool, folder = importlib.import_module(sys.argv[1]), Path(sys.argv[2])
refuse = {"inno": {"more": "[Code]\nfunction InitializeSetup: Boolean; begin Result := False; end;"}, "nsis": {"before": "  Abort"}}[sys.argv[1]]
folder.mkdir(parents=True, exist_ok=True)
shutil.copy(tool.setup("2.4.1"), folder / "good.exe")
shutil.copy(tool.setup("2.4.1", **refuse), folder / "bad.exe")
