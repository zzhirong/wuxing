#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五形（wuxing）快捷造词、暂存审核、合并主词库与自动本地部署工具（零第三方依赖）

工作流：
  1. add    : 加词到临时暂存词库 ext_dicts/pending_words.dict.yaml（支持 --deploy 立即重建并触发鼠须管部署）
  2. list   : 查看当前待审核的临时词库（含自动计算的 4/5 码与重码预览）
  3. merge  : 将临时词库去重合入正式词库 ext_dicts/custom_additions.dict.yaml，删除临时词库，并重新构建部署
  4. deploy : 重新构建词库，复制到 ~/Library/Rime/ 并自动触发 Squirrel --reload（可选 --android 同步手机）
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import build as wx_build  # noqa: E402

PENDING_PATH = ROOT_DIR / "ext_dicts" / "pending_words.dict.yaml"
CUSTOM_PATH = ROOT_DIR / "ext_dicts" / "custom_additions.dict.yaml"
LABELS_ASSET_PATH = ROOT_DIR / "ext_dicts" / "qwen4_max_labels.tsv"
BUILT_DICT_PATH = ROOT_DIR / "dist" / "rime" / "wuxing.dict.yaml"
RIME_USER_DIR = Path.home() / "Library" / "Rime"
RIME_8105_PATH = RIME_USER_DIR / "8105.dict.yaml"
SQUIRREL_BIN = Path("/Library/Input Methods/Squirrel.app/Contents/MacOS/Squirrel")

PENDING_HEADER = """# Rime ext dictionary - 五形本地临时造词暂存表（已加入 .gitignore）
# encoding: utf-8
# 审核无误后运行 `make merge` 合入 ext_dicts/custom_additions.dict.yaml 并自动清空本文件。
---
name: pending_words
version: "1.0"
sort: by_weight
...
"""

CUSTOM_HEADER = """# Rime ext dictionary - 五形人工精选补充词库
# encoding: utf-8
# 说明：由 scripts/add_word.py merge（或 make merge）从临时词库合并而来，纳入主构建与 GitHub Release。
---
name: custom_additions
version: "1.0"
sort: by_weight
...
"""


def build_flypy_reverse_map() -> dict:
    """构造 小鹤双拼2码 -> 常见标准拼音 的兜底映射（当 8105.dict.yaml 不可用时使用）。"""
    rev = {}
    for py, sp in wx_build.ZERO_INITIAL.items():
        rev.setdefault(sp, py)
    # 常用声母+韵母组合，优先保留标准常见拼写
    for sm, sm_k in wx_build.SHENGMU.items():
        for ym, ym_k in wx_build.YUNMU.items():
            if "ü" in ym:
                continue
            py = sm + ym
            if wx_build.pinyin_to_flypy(py) == sm_k + ym_k:
                rev.setdefault(sm_k + ym_k, py)
    return rev


def load_char_pinyin_table(char_sp: dict) -> dict:
    """返回 {单字: [(pinyin, weight), ...]}，按词频降序。优先读 ~/Library/Rime/8105.dict.yaml。"""
    table = defaultdict(list)
    if RIME_8105_PATH.exists():
        seen = set()
        for parts in wx_build.iter_dict_lines(RIME_8105_PATH):
            if len(parts) < 2:
                continue
            ch, py = parts[0].strip(), parts[1].strip().lower()
            if len(ch) != 1 or not wx_build.PINYIN_RE.match(py):
                continue
            wt = int(parts[2].strip()) if (len(parts) >= 3 and parts[2].strip().isdigit()) else 1
            if (ch, py) not in seen:
                seen.add((ch, py))
                table[ch].append((py, wt))
        for ch in table:
            table[ch].sort(key=lambda x: -x[1])

    # 兜底：从 flypydz 推算 8105 中缺失的单字读音
    rev_map = build_flypy_reverse_map()
    for ch, sp in char_sp.items():
        if ch not in table and sp in rev_map:
            table[ch].append((rev_map[sp], 1))
    return table


def lookup_exact_word_in_asset(word: str):
    """若词存在于 10.8 万条 AI 标注资产（来自雾凇 base.dict.yaml），直接取出校对拼音与真实词频。"""
    if not LABELS_ASSET_PATH.exists():
        return None
    prefix = word + "\t"
    with LABELS_ASSET_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.startswith(prefix):
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 4 and parts[3].isdigit():
                    return parts[1].strip().lower(), int(parts[3])
    return None


def resolve_pinyin(word: str, explicit_pinyin: str, char_py_table: dict):
    """返回 (pinyin_str, suggested_weight_or_None, polyphonic_notes_list, source_tag)。"""
    if explicit_pinyin and explicit_pinyin.strip():
        pys = explicit_pinyin.strip().lower().split()
        if len(pys) != len(word):
            raise ValueError(f"拼音音节数({len(pys)})与词长({len(word)})不一致: {word!r} vs {explicit_pinyin!r}")
        for py in pys:
            if wx_build.pinyin_to_flypy(py) is None:
                raise ValueError(f"无法识别的拼音音节: {py!r}")
        return " ".join(pys), None, [], "manual"

    exact = lookup_exact_word_in_asset(word)
    if exact:
        py_str, wt = exact
        return py_str, wt, [], "rime_ice_asset"

    pys = []
    poly_notes = []
    for ch in word:
        cands = char_py_table.get(ch, [])
        if not cands:
            raise ValueError(f"无法自动推算「{ch}」的拼音，请手动传入拼音参数")
        pys.append(cands[0][0])
        if len(cands) > 1:
            # 仅提示词频达到主读音 5% 以上或前 3 个读音的多音字
            top_wt = max(cands[0][1], 1)
            alts = [p for p, w in cands[:3] if w >= top_wt * 0.05]
            if len(alts) > 1:
                poly_notes.append(f"{ch}({'/'.join(alts)})")
    return " ".join(pys), None, poly_notes, "char_table"


def load_encoding_context():
    cfg = json.loads((ROOT_DIR / "config.json").read_text(encoding="utf-8"))
    wx_build.ensure_official_tables(cfg, mirror=os.environ.get("MIRROR", ""), force=False)
    first_shape, char_sp, _ = wx_build.load_single_char_table(
        ROOT_DIR / cfg["official"]["single_char"],
        extra_paths=[
            ROOT_DIR / cfg["official"]["primary"],
            ROOT_DIR / cfg["official"]["secondary"],
        ],
    )
    return cfg, first_shape, char_sp


def load_built_dict_index():
    """加载当前 dist/rime/wuxing.dict.yaml 的编码索引与词索引。"""
    by_code = defaultdict(list)
    by_word = defaultdict(list)
    if not BUILT_DICT_PATH.exists():
        return by_code, by_word
    for parts in wx_build.iter_dict_lines(BUILT_DICT_PATH):
        if len(parts) >= 3:
            w, c, wt = parts[0], parts[1], int(parts[2])
            by_code[c].append((w, wt))
            by_word[w].append((c, wt))
    return by_code, by_word


def compute_codes(word: str, py_str: str, first_shape: dict):
    if word[0] not in first_shape:
        raise ValueError(f"首字「{word[0]}」不在单字形码表中，无法计算第 5 码")
    pys = py_str.split()
    sp = [wx_build.pinyin_to_flypy(py) for py in pys]
    if any(x is None for x in sp):
        raise ValueError(f"拼音转双拼失败: {py_str!r}")
    c4 = wx_build.encode_word_4_from_sp(sp)
    if not c4:
        raise ValueError(f"无法为「{word}」生成 4 码")
    c5 = c4 + first_shape[word[0]]
    return c4, c5


def preview_slot(word: str, c4: str, c5: str, by_code: dict):
    c4_list = [w for w, _ in by_code.get(c4, []) if w != word]
    c5_list = [w for w, _ in by_code.get(c5, []) if w != word]
    if not c4_list:
        return c4, "4码空槽唯一"
    if not c5_list:
        return c5, f"5码唯一（4码已有: {'/'.join(c4_list[:2])}）"
    return c5, f"5码重码（同码已有: {'/'.join(c5_list[:2])}）"


def read_dict_entries(path: Path) -> list:
    """读取 dict.yaml 里的 (word, pinyin, weight) 列表。"""
    if not path.exists():
        return []
    out = []
    for parts in wx_build.iter_dict_lines(path):
        if len(parts) >= 3 and parts[2].strip().isdigit():
            out.append((parts[0].strip(), parts[1].strip().lower(), int(parts[2].strip())))
        elif len(parts) >= 2:
            out.append((parts[0].strip(), parts[1].strip().lower(), 20000))
    return out


def write_dict_with_comments(path: Path, header: str, entries: list, comments: dict = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    comments = comments or {}
    lines = [header.rstrip("\n")]
    for w, py, wt in entries:
        cmt = comments.get((w, py))
        if cmt:
            lines.append(f"# {cmt}")
        lines.append(f"{w}\t{py}\t{wt}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_build_and_deploy(android: bool = False, quiet: bool = False):
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "scripts" / "build.py")],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"build.py 构建失败:\n{proc.stderr or proc.stdout}")

    if RIME_USER_DIR.exists():
        shutil.copy2(ROOT_DIR / "dist" / "rime" / "wuxing.dict.yaml", RIME_USER_DIR / "wuxing.dict.yaml")
        shutil.copy2(ROOT_DIR / "dist" / "rime" / "wuxing.schema.yaml", RIME_USER_DIR / "wuxing.schema.yaml")
        lua_dir = RIME_USER_DIR / "lua"
        lua_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT_DIR / "dist" / "rime" / "lua" / "wuxing_date.lua", lua_dir / "wuxing_date.lua")
        if not quiet:
            print(f"[部署] 已同步词库与方案到 {RIME_USER_DIR}")
    else:
        if not quiet:
            print(f"[提示] 未检测到 Rime 用户目录 {RIME_USER_DIR}，仅完成本地构建。")

    reloaded = False
    if SQUIRREL_BIN.exists():
        r = subprocess.run([str(SQUIRREL_BIN), "--reload"], capture_output=True, text=True)
        if r.returncode == 0:
            reloaded = True
            if not quiet:
                print("[部署] 已自动触发鼠须管 Squirrel --reload 重新部署！")
        elif not quiet:
            print(f"[警告] Squirrel --reload 返回 {r.returncode}: {(r.stderr or r.stdout).strip()}")

    if android:
        adb = shutil.which("adb")
        if not adb:
            raise RuntimeError("未找到 adb 命令，无法推送到手机")
        r = subprocess.run(
            [adb, "push", str(ROOT_DIR / "dist" / "rime" / "wuxing.dict.yaml"), "/sdcard/rime/wuxing.dict.yaml"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"adb push 失败: {(r.stderr or r.stdout).strip()}")
        if not quiet:
            print("[手机] 已推送到 /sdcard/rime/wuxing.dict.yaml（请在 Trime 中点击「部署」生效）")

    return reloaded


def cmd_add(args):
    words = [w.strip() for w in args.words if w.strip()]
    if not words:
        raise ValueError("请提供至少一个要添加的中文词")
    if args.pinyin and len(words) > 1:
        raise ValueError("指定 --pinyin 时一次只能添加一个词")

    _, first_shape, char_sp = load_encoding_context()
    char_py_table = load_char_pinyin_table(char_sp)
    by_code, by_word = load_built_dict_index()

    pending_entries = read_dict_entries(PENDING_PATH)
    pending_map = {(w, py): wt for w, py, wt in pending_entries}
    pending_words_by_w = {w: py for w, py, _ in pending_entries}
    custom_entries = read_dict_entries(CUSTOM_PATH)
    custom_pairs = {(w, py) for w, py, _ in custom_entries}

    today = datetime.now().strftime("%Y-%m-%d")
    added_summaries = []
    skipped_summaries = []

    for word in words:
        if len(word) < 2 or not wx_build.CJK_RE.match(word):
            raise ValueError(f"「{word}」不是合法的中文多字词（需至少 2 个汉字）")

        py_str, asset_wt, poly_notes, _ = resolve_pinyin(word, args.pinyin, char_py_table)
        wt = args.weight if args.weight is not None else max(asset_wt or 0, 20000)
        c4, c5 = compute_codes(word, py_str, first_shape)
        target_code, slot_desc = preview_slot(word, c4, c5, by_code)

        # 检查是否已在正式词库中（允许用户用 --pinyin 修正待审词或 --force 强制添加多音词）
        if word in by_word and not args.force and word not in pending_words_by_w:
            existing_codes = "/".join(c for c, _ in by_word[word])
            skipped_summaries.append(f"{word} 已在词库中 ({existing_codes})")
            continue
        if (word, py_str) in custom_pairs and not args.force:
            skipped_summaries.append(f"{word} 已在 custom_additions 中")
            continue

        # 若该词已在 pending 中且本次更换了拼音（例如修正多音字），替换旧行
        if word in pending_words_by_w and pending_words_by_w[word] != py_str and not args.force:
            old_py = pending_words_by_w[word]
            pending_entries = [(w, p, t) for (w, p, t) in pending_entries if not (w == word and p == old_py)]
            pending_map.pop((word, old_py), None)

        if (word, py_str) in pending_map:
            pending_entries = [(w, p, max(t, wt) if (w == word and p == py_str) else t) for (w, p, t) in pending_entries]
        else:
            pending_entries.append((word, py_str, wt))
        pending_map[(word, py_str)] = wt
        pending_words_by_w[word] = py_str

        poly_hint = f" [多音:{','.join(poly_notes)}]" if poly_notes else ""
        added_summaries.append((word, py_str, target_code, slot_desc, poly_hint))

    if not added_summaries:
        msg = "ℹ️ 无需添加：" + "；".join(skipped_summaries)
        print(msg)
        return

    # 重新写入暂存文件并附带可读审核注释
    comments = {}
    for w, py, wt in pending_entries:
        c4, c5 = compute_codes(w, py, first_shape)
        tcode, sdesc = preview_slot(w, c4, c5, by_code)
        comments[(w, py)] = f"[{today}] 编码={tcode} | {sdesc}"
    write_dict_with_comments(PENDING_PATH, PENDING_HEADER, pending_entries, comments)

    reloaded = False
    if args.deploy:
        reloaded = run_build_and_deploy(android=args.android, quiet=args.compact)

    if args.compact:
        parts = [f"{w}({py})→{code}[{desc.split('（')[0]}]{hint}" for w, py, code, desc, hint in added_summaries]
        deploy_tag = "并已部署" if (args.deploy and reloaded) else ("并已构建" if args.deploy else "已暂存")
        print(f"✅ {deploy_tag}: {'；'.join(parts)}（待审共 {len(pending_entries)} 词）")
    else:
        for w, py, code, desc, hint in added_summaries:
            print(f"[暂存] {w}\t{py}\t-> 编码 {code}（{desc}）{hint}")
        if skipped_summaries:
            for s in skipped_summaries:
                print(f"[跳过] {s}")
        print(f"[汇总] 临时词库 {PENDING_PATH} 当前共有 {len(pending_entries)} 条待审核。")
        if not args.deploy:
            print("提示：可运行 `make deploy` 立即本地试打，攒够后运行 `make merge` 合入主词库并清空临时文件。")


def cmd_list(args):
    pending_entries = read_dict_entries(PENDING_PATH)
    if not pending_entries:
        print("当前没有待审核的临时词条（ext_dicts/pending_words.dict.yaml 为空或不存在）。")
        return
    _, first_shape, _ = load_encoding_context()
    by_code, _ = load_built_dict_index()
    print(f"=== 待审核临时词库（共 {len(pending_entries)} 条）===")
    print(f"{'#':>3}  {'词语':<10} {'拼音':<18} {'词频':>7}  {'编码':<6} 状态")
    print("-" * 68)
    for idx, (w, py, wt) in enumerate(pending_entries, 1):
        c4, c5 = compute_codes(w, py, first_shape)
        tcode, sdesc = preview_slot(w, c4, c5, by_code)
        print(f"{idx:>3}  {w:<10} {py:<18} {wt:>7}  {tcode:<6} {sdesc}")
    print("\n审核无误后运行 `make merge` 合入主词库、删除临时文件并自动部署。")


def cmd_merge(args):
    pending_entries = read_dict_entries(PENDING_PATH)
    if not pending_entries:
        if args.compact:
            print("ℹ️ 没有待合并的临时词条")
        else:
            print("[跳过] 临时词库为空或不存在，无需合并。")
        return

    custom_entries = read_dict_entries(CUSTOM_PATH)
    merged = {}
    order = []
    for w, py, wt in custom_entries:
        merged[(w, py)] = wt
        order.append((w, py))

    newly_added = 0
    for w, py, wt in pending_entries:
        if (w, py) not in merged:
            merged[(w, py)] = wt
            order.append((w, py))
            newly_added += 1
        elif wt > merged[(w, py)]:
            merged[(w, py)] = wt

    final_entries = [(w, py, merged[(w, py)]) for (w, py) in order]
    write_dict_with_comments(CUSTOM_PATH, CUSTOM_HEADER, final_entries)

    # 删除临时词库（等下次再攒）
    if PENDING_PATH.exists():
        PENDING_PATH.unlink()

    reloaded = False
    if not args.no_deploy:
        reloaded = run_build_and_deploy(android=args.android, quiet=args.compact)

    if args.compact:
        deploy_tag = "并已自动部署" if (not args.no_deploy and reloaded) else ""
        print(f"🚀 已合并 {newly_added} 词至主词库并清空临时文件{deploy_tag}（手工库共 {len(final_entries)} 词）")
    else:
        print(f"[合并] 新增 {newly_added} 条到 {CUSTOM_PATH}（当前累计 {len(final_entries)} 条）")
        print(f"[清理] 已删除临时词库 {PENDING_PATH}")


def cmd_deploy(args):
    reloaded = run_build_and_deploy(android=args.android, quiet=args.compact)
    if args.compact:
        print("🚀 五形词库已重建并触发鼠须管部署" if reloaded else "🚀 五形词库已重建并同步到 Rime 目录")


def main():
    parser = argparse.ArgumentParser(description="五形快捷造词、合并主词库与自动本地部署工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", help="添加新词到临时暂存词库 ext_dicts/pending_words.dict.yaml")
    p_add.add_argument("words", nargs="+", help="要添加的一个或多个中文词")
    p_add.add_argument("--pinyin", default="", help="手动指定拼音（多音字时使用，空格分隔，如 'zhong yao'）")
    p_add.add_argument("--weight", type=int, default=None, help="词频权重（默认 20000，若命中雾凇词库则取较大值）")
    p_add.add_argument("--deploy", action="store_true", help="写入后立即重建词库并触发鼠须管部署")
    p_add.add_argument("--android", action="store_true", help="配合 --deploy 一并 adb push 到手机")
    p_add.add_argument("--force", action="store_true", help="即使词库中已有该词也强制加入（例如补多音读法）")
    p_add.add_argument("--compact", action="store_true", help="单行精简输出（供 Raycast Toast 使用）")

    sub.add_parser("list", help="列出临时词库中的所有待审核词条")

    p_merge = sub.add_parser("merge", help="合并临时词库到主词库，删除临时文件并重新构建部署")
    p_merge.add_argument("--no-deploy", action="store_true", help="仅合并与清理，不触发本地重建与部署")
    p_merge.add_argument("--android", action="store_true", help="部署时一并 adb push 到手机")
    p_merge.add_argument("--compact", action="store_true", help="单行精简输出（供 Raycast Toast 使用）")

    p_deploy = sub.add_parser("deploy", help="重新构建词库、同步到 ~/Library/Rime/ 并触发 Squirrel --reload")
    p_deploy.add_argument("--android", action="store_true", help="同时 adb push 到手机 /sdcard/rime/")
    p_deploy.add_argument("--compact", action="store_true", help="单行精简输出")

    args = parser.parse_args()
    try:
        if args.cmd == "add":
            cmd_add(args)
        elif args.cmd == "list":
            cmd_list(args)
        elif args.cmd == "merge":
            cmd_merge(args)
        elif args.cmd == "deploy":
            cmd_deploy(args)
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr if not getattr(args, "compact", False) else sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
