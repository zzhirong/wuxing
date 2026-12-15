#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title wxmerge - 合并临时词库并部署
# @raycast.mode compact

# Optional parameters:
# @raycast.icon 🚀
# @raycast.packageName wuxing

# Documentation:
# @raycast.description 将临时词库合入主词库、删除临时文件，并自动重建与触发鼠须管部署
# @raycast.author zzhirong

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ADD_SCRIPT = ROOT_DIR / "scripts" / "add_word.py"

res = subprocess.run(
    [sys.executable, str(ADD_SCRIPT), "merge", "--compact"],
    cwd=str(ROOT_DIR),
    capture_output=True,
    text=True,
)
out = (res.stdout or res.stderr).strip()
if out:
    print(out.splitlines()[-1])
sys.exit(res.returncode)
