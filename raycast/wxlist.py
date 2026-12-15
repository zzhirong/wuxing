#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title wxlist - 查看待审词
# @raycast.mode fullOutput

# Optional parameters:
# @raycast.icon 📋
# @raycast.packageName wuxing

# Documentation:
# @raycast.description 查看当前暂存在 ext_dicts/pending_words.dict.yaml 中的待审核词条与编码预览
# @raycast.author zzhirong

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ADD_SCRIPT = ROOT_DIR / "scripts" / "add_word.py"

res = subprocess.run([sys.executable, str(ADD_SCRIPT), "list"], cwd=str(ROOT_DIR))
sys.exit(res.returncode)
