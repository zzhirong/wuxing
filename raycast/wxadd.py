#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title wxadd - 五形加词
# @raycast.mode compact

# Optional parameters:
# @raycast.icon ⌨️
# @raycast.packageName wuxing
# @raycast.argument1 { "type": "text", "placeholder": "词语（支持空格分隔多个词）" }
# @raycast.argument2 { "type": "text", "placeholder": "拼音（多音字选填，空格隔开）", "optional": true }

# Documentation:
# @raycast.description 将新词加入五形临时暂存词库，并自动重建词库与触发鼠须管部署
# @raycast.author zzhirong

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ADD_SCRIPT = ROOT_DIR / "scripts" / "add_word.py"


def main():
    raw_words = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    pinyin = sys.argv[2].strip() if len(sys.argv) > 2 else ""

    words = [w for w in raw_words.replace("，", " ").replace(",", " ").split() if w]
    if not words:
        print("❌ 请输入要添加的中文词")
        sys.exit(1)

    cmd = [sys.executable, str(ADD_SCRIPT), "add", *words, "--deploy", "--compact"]
    if pinyin:
        cmd.extend(["--pinyin", pinyin])

    res = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True)
    out = (res.stdout or res.stderr).strip()
    if out:
        print(out.splitlines()[-1])
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
