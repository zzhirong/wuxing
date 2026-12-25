#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五形（wuxing）纯 5 码大词库盲打构建脚本（Python 3 标准库，零第三方依赖）

核心规则：
  1. 构建前自动拉取基础单字与官方 1~4 码底表至 official/（不随仓库分发）；
  2. 100% 兼容原版小鹤 1~4 码习惯与顺位（单字与 1~4 码底表词条保留原位，不新增 4 码重码）；
  3. 联合 flypydz / primary / secondary 提取 4 码与 3 码单字首形，避免上游单字表缺字导致丢词；
  4. 扩展词按词频优先填补未占用的空 4 码槽位；
  5. 其余扩展词落入 5 码（4码音 + 首字首形），同码内按真实词频降序排顺位：
     - 第 1 选必留（空格上屏，5 码唯一时自动上屏）；
     - 第 2 选词频 >= min_5c_secondary_weight（默认 1000）保留（分号 ; 选重）；
     - 第 3 选词频 >= min_5c_third_weight（默认 5000）高频豁免保留（单引号 ' 选重）。
"""

import argparse
import json
import os
import re
import shutil
import sys
import time
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CJK_RE = re.compile(r"^[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]+$")
CODE_RE = re.compile(r"^[a-z]+$")
PINYIN_RE = re.compile(r"^[a-züv]+(\s+[a-züv]+)*$")

SHENGMU = {
    "zh": "v", "ch": "i", "sh": "u",
    "b": "b", "p": "p", "m": "m", "f": "f",
    "d": "d", "t": "t", "n": "n", "l": "l",
    "g": "g", "k": "k", "h": "h",
    "j": "j", "q": "q", "x": "x",
    "r": "r", "z": "z", "c": "c", "s": "s",
    "y": "y", "w": "w",
}

YUNMU = {
    "iu": "q", "ei": "w", "e": "e", "uan": "r", "ue": "t", "ve": "t", "üe": "t",
    "un": "y", "u": "u", "i": "i", "o": "o", "uo": "o", "ie": "p",
    "a": "a", "ong": "s", "iong": "s", "ai": "d", "en": "f", "eng": "g",
    "ang": "h", "an": "j", "ing": "k", "uai": "k", "iang": "l", "uang": "l",
    "ou": "z", "ia": "x", "ua": "x", "ao": "c", "ui": "v", "v": "v", "ü": "v",
    "in": "b", "iao": "n", "ian": "m", "er": "r",
}

ZERO_INITIAL = {
    "a": "aa", "ai": "ai", "an": "an", "ang": "ah", "ao": "ao",
    "e": "ee", "ei": "ei", "en": "en", "eng": "eg", "er": "er",
    "o": "oo", "ou": "ou",
}

RIME_SCHEMA_TEMPLATE = """# Rime schema settings
# encoding: utf-8
# {schema_name} ({schema_id}) — 由 scripts/build.py 自动生成

schema:
  schema_id: {schema_id}
  name: {schema_name}
  version: "{build_version}"
  author:
    - 五形方案：zzhirong
    - 兼容编码体系：小鹤音形 (flypy.cc)
  description: |
    兼容小鹤音形编码规则的纯 5 码大词库盲打方案（非官方第三方项目）。
    100% 兼容原版小鹤 1~4 码字词习惯与顺位，不新增 4 码重码；
    扩展词库基于雾凇基础词库经 AI 过滤提纯，扩展词走 4→5 码（+首字首形）去重，
    5 码唯一自动上屏，空格首选 / 分号 ; 次选 / 单引号 ' 第 3 选，支持 orq/osj/oxq 日期时间输入。

punctuator:
  import_preset: default

switches:
  - name: ascii_mode
    reset: 0
    states: [ 中文, 英文 ]
  - name: full_shape
    states: [ 半角, 全角 ]
  - name: simplification
    states: [ 简, 繁 ]
    reset: 0
  - name: ascii_punct
    states: [ 。，, ．， ]
    reset: 0

engine:
  processors:
    - ascii_composer
    - recognizer
    - key_binder
    - speller
    - punctuator
    - selector
    - navigator
    - express_editor
  segmentors:
    - ascii_segmentor
    - matcher
    - abc_segmentor
    - punct_segmentor
    - fallback_segmentor
  translators:
    - punct_translator
    - table_translator
    - table_translator@custom_phrase
    - lua_translator@*wuxing_date
  filters:
    - simplifier@simplification
    - uniquifier

speller:
  alphabet: "abcdefghijklmnopqrstuvwxyz"
  initials: "abcdefghijklmnopqrstuvwxyz"
  max_code_length: {max_code_length}
  auto_select: {auto_select}
  auto_select_pattern: ^[a-z]{{{max_code_length}}}$
  auto_clear: max_length

translator:
  dictionary: {schema_id}
  enable_charset_filter: false
  enable_sentence: false
  enable_completion: {enable_completion}
  enable_user_dict: false

custom_phrase:
  dictionary: ""
  user_dict: {schema_id}_user
  db_class: stabledb
  enable_completion: false
  enable_sentence: false
  initial_quality: 99

recognizer:
  import_preset: default

simplification:
  opencc_config: s2tw.json
  option_name: simplification
  tips: all

key_binder:
  import_preset: default
  bindings:
    - {{accept: bracketleft, send: Page_Up, when: paging}}
    - {{accept: bracketright, send: Page_Down, when: has_menu}}
    - {{accept: semicolon, send: 2, when: has_menu}}
    - {{accept: apostrophe, send: 3, when: has_menu}}
    - {{accept: "Tab", send: Escape, when: composing}}
    - {{accept: "Shift+space", toggle: full_shape, when: always}}
    - {{accept: "Control+period", toggle: ascii_punct, when: always}}
    - {{accept: "Control+j", toggle: simplification, when: always}}

menu:
  page_size: 5
"""


def ensure_official_tables(cfg: dict, mirror: str = "", force: bool = False, timeout: int = 30):
    sources = cfg.get("official_sources", {})
    if not sources:
        return

    mirror_prefix = mirror.strip()
    if mirror_prefix and not mirror_prefix.endswith("/"):
        mirror_prefix += "/"

    ua = os.environ.get("WUXING_USER_AGENT", "Mozilla/5.0 (compatible; wuxing-builder/1.0)")

    for rel_path, raw_url in sources.items():
        dst = ROOT_DIR / rel_path
        if not force and dst.exists() and dst.stat().st_size > 0:
            continue

        dst.parent.mkdir(parents=True, exist_ok=True)
        url = f"{mirror_prefix}{raw_url}" if mirror_prefix else raw_url
        print(f"[下载] {rel_path} <- {url}")
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        tmp = dst.with_suffix(dst.suffix + ".tmp")
        last_exc = None
        for attempt in range(1, 4):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = resp.read()
                if not data:
                    raise RuntimeError("返回内容为空")
                tmp.write_bytes(data)
                tmp.replace(dst)
                print(f"[完成] {rel_path} ({len(data):,} bytes)")
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if tmp.exists():
                    tmp.unlink(missing_ok=True)
                if attempt < 3:
                    print(f"[重试 {attempt}/3] {rel_path}: {exc}")
                    time.sleep(attempt)
        if last_exc is not None:
            raise RuntimeError(
                f"下载底表失败: {rel_path} ({url})\n"
                f"原因: {last_exc}\n"
                "提示：国内网络可尝试 `make build MIRROR=https://ghfast.top/`，"
                "或手动将 4 份底表放入 official/ 目录后再构建。"
            ) from last_exc


def pinyin_to_flypy(py: str):
    py = py.strip().lower()
    if py in ZERO_INITIAL:
        return ZERO_INITIAL[py]
    if len(py) >= 2 and py[:2] in ("zh", "ch", "sh"):
        s, rest = SHENGMU[py[:2]], py[2:]
    elif py and py[0] in SHENGMU:
        s, rest = SHENGMU[py[0]], py[1:]
    else:
        return None
    return s + YUNMU[rest] if rest in YUNMU else None


def encode_word_4_from_sp(sp_list: list):
    n = len(sp_list)
    if n == 2:
        return sp_list[0] + sp_list[1]
    if n == 3:
        return sp_list[0][0] + sp_list[1][0] + sp_list[2]
    if n >= 4:
        return sp_list[0][0] + sp_list[1][0] + sp_list[2][0] + sp_list[-1][0]
    return None


def iter_dict_lines(path: Path):
    with path.open("r", encoding="utf-8") as f:
        lines = f.readlines()
    start = 0
    for i, line in enumerate(lines[:100]):
        if line.strip() == "...":
            start = i + 1
            break
    for line in lines[start:]:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        yield s.split("\t")


def load_single_char_table(dz_path: Path, extra_paths: list = None):
    if not dz_path.exists():
        raise FileNotFoundError(f"找不到单字底表: {dz_path}")
    paths = [dz_path] + [p for p in (extra_paths or []) if p.exists()]
    first_shape, char_sp, char_sps = {}, {}, defaultdict(list)
    # 优先 4 码单字，再用 3 码单字补漏（小鹤 3/4 码单字第 3 位均为首形）
    for target_len in (4, 3):
        for path in paths:
            for parts in iter_dict_lines(path):
                if len(parts) >= 2 and len(parts[0]) == 1 and len(parts[1]) == target_len:
                    ch, code = parts[0], parts[1]
                    if "a" <= code[2] <= "z" and ch not in first_shape:
                        first_shape[ch] = code[2]
                    sp = code[:2]
                    if ch not in char_sp:
                        char_sp[ch] = sp
                    if sp not in char_sps[ch]:
                        char_sps[ch].append(sp)
    return first_shape, char_sp, char_sps


def resolve_c4_with_short_hint(word: str, short_code: str, char_sp: dict, char_sps: dict):
    if any(ch not in char_sp for ch in word):
        return None
    sps = []
    for idx, ch in enumerate(word):
        if idx < len(short_code):
            hint_initial = short_code[idx]
            sp = next((s for s in char_sps.get(ch, []) if s[0] == hint_initial), char_sp[ch])
        else:
            sp = char_sp[ch]
        sps.append(sp)
    return encode_word_4_from_sp(sps)


def load_official_tables(cfg: dict, first_shape: dict):
    primary_path = ROOT_DIR / cfg["official"]["primary"]
    secondary_path = ROOT_DIR / cfg["official"]["secondary"]
    extra_short_paths = [ROOT_DIR / p for p in cfg["official"].get("extra_short", [])]
    move_dup = cfg["rules"].get("move_official_4c_collisions_to_5c", False)

    short_and_single = []
    seen_short_single = set()
    short_2c_words = []
    official_4c_locked = []
    official_4c_collisions = []
    occupied_4c = set()
    official_pair_set = set()

    for path, base_wt in [(primary_path, 1000000), (secondary_path, 500000)]:
        if not path.exists():
            raise FileNotFoundError(f"找不到官方底表: {path}")
        code_pos = Counter()
        for parts in iter_dict_lines(path):
            if len(parts) < 2:
                continue
            w, c = parts[0], parts[1]
            if not CJK_RE.match(w) or not CODE_RE.match(c):
                continue

            if len(c) < 4 or len(w) == 1:
                if (w, c) not in seen_short_single:
                    seen_short_single.add((w, c))
                    pos = code_pos[c]
                    code_pos[c] += 1
                    short_and_single.append((w, c, base_wt - pos))
                    if len(c) == 2 and len(w) >= 2:
                        short_2c_words.append((w, c, base_wt))
                if len(c) == 4:
                    occupied_4c.add(c)
                continue

            if len(c) == 4 and len(w) >= 2:
                if (w, c) in official_pair_set:
                    continue
                official_pair_set.add((w, c))
                if not move_dup or c not in occupied_4c:
                    occupied_4c.add(c)
                    pos = code_pos[c]
                    code_pos[c] += 1
                    official_4c_locked.append((w, c, base_wt - pos))
                elif w[0] in first_shape:
                    official_4c_collisions.append((w, c))
                else:
                    pos = code_pos[c]
                    code_pos[c] += 1
                    official_4c_locked.append((w, c, base_wt - pos))

    for path in extra_short_paths:
        if not path.exists():
            continue
        code_pos = Counter()
        for parts in iter_dict_lines(path):
            if len(parts) < 2:
                continue
            w, c = parts[0], parts[1]
            if CJK_RE.match(w) and CODE_RE.match(c) and len(c) < 4 and (w, c) not in seen_short_single:
                seen_short_single.add((w, c))
                pos = code_pos[c]
                code_pos[c] += 1
                short_and_single.append((w, c, 800000 - pos))

    ref_weights = {}
    weights_ref_rel = cfg["official"].get("weights_ref")
    if weights_ref_rel:
        wpath = ROOT_DIR / weights_ref_rel
        if wpath.exists():
            for parts in iter_dict_lines(wpath):
                if len(parts) >= 2 and parts[1].strip().isdigit():
                    ref_weights[parts[0].strip()] = int(parts[1].strip())

    return short_and_single, short_2c_words, official_4c_locked, official_4c_collisions, occupied_4c, official_pair_set, ref_weights


def load_ext_dicts(ext_paths: list, first_shape: dict, char_sp: dict, official_pair_set: set, ref_weights: dict, sp_freq: dict = None):
    candidates = {}
    for p in ext_paths:
        path = Path(p) if Path(p).is_absolute() else (ROOT_DIR / p)
        if not path.exists():
            raise FileNotFoundError(f"找不到扩展词库文件: {path}")

        for parts in iter_dict_lines(path):
            w = parts[0].strip()
            if len(w) < 2 or not CJK_RE.match(w):
                continue

            pys, wt = None, 100
            if len(parts) >= 2 and PINYIN_RE.match(parts[1].strip().lower()):
                pys = parts[1].strip().lower().split()
                if len(parts) >= 3 and parts[2].strip().isdigit():
                    wt = int(parts[2].strip())
            elif len(parts) >= 2 and parts[1].strip().isdigit():
                wt = int(parts[1].strip())

            if w not in ref_weights or wt > ref_weights[w]:
                ref_weights[w] = wt

            if w[0] not in first_shape:
                continue

            if pys is not None:
                if len(pys) != len(w):
                    continue
                sp = [pinyin_to_flypy(py) for py in pys]
                if any(x is None for x in sp):
                    continue
                if sp_freq is not None:
                    w_add = max(wt, 1)
                    for ch, s in zip(w, sp):
                        sp_freq[ch][s] += w_add
            else:
                if any(ch not in char_sp for ch in w):
                    continue
                sp = [char_sp[ch] for ch in w]

            c4 = encode_word_4_from_sp(sp)
            if not c4 or (w, c4) in official_pair_set:
                continue
            key = (w, c4)
            if key not in candidates or wt > candidates[key][1]:
                candidates[key] = (first_shape[w[0]], wt)

    return sorted(candidates.items(), key=lambda x: x[1][1], reverse=True)


def render_line(template: str, word: str, code: str, weight: int, rank: int) -> str:
    return template.format_map({
        "word": word, "词语": word, "词": word,
        "code": code, "编码": code,
        "weight": weight, "词频": weight,
        "rank": rank, "序号": rank,
        "length": len(code), "码长": len(code),
    })


def write_target(out_path: Path, entries: list, template: str, newline: str = "\n", header: str = ""):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tpl = template.replace("\\t", "\t").replace("\\n", "\n").replace("\\r", "\r")
    code_ranks = Counter()
    lines = []
    for w, c, wt in entries:
        code_ranks[c] += 1
        lines.append(render_line(tpl, w, c, wt, code_ranks[c]))
    content = (header or "") + newline.join(lines) + newline
    with out_path.open("w", encoding="utf-8", newline="") as f:
        f.write(content)


def generate_report(word_entries: list, meta: dict, schema_name: str, schema_id: str, build_version: str, ref_weights: dict = None) -> str:
    buckets = defaultdict(list)
    by_len = {4: defaultdict(list), 5: defaultdict(list)}
    total_w = 0
    weighted_len = 0

    for w, c, rime_wt in word_entries:
        stat_wt = ref_weights.get(w, 10000) if (ref_weights is not None and len(c) == 4 and rime_wt >= 400000) else rime_wt
        buckets[c].append((w, rime_wt, stat_wt))
        if len(c) in by_len:
            by_len[len(c)][c].append((w, rime_wt, stat_wt))
        total_w += stat_wt
        weighted_len += len(c) * stat_wt

    n, u = len(word_entries), len(buckets)
    dup_rate = (n - u) / n * 100 if n else 0.0
    in_col_words = sum(len(v) for v in buckets.values() if len(v) >= 2)
    non_top1_w = sum(
        sum(x[2] for x in sorted(v, key=lambda x: x[1], reverse=True)[1:])
        for v in buckets.values()
        if len(v) > 1
    )
    w_dup_rate = non_top1_w / total_w * 100 if total_w else 0.0
    avg_len_s = sum(len(c) for _, c, _ in word_entries) / n if n else 0.0
    avg_len_w = weighted_len / total_w if total_w else 0.0

    size_hist = Counter(len(v) for v in buckets.values() if len(v) >= 2)
    s2, s3 = size_hist[2], size_hist[3]
    s4p = sum(cnt for sz, cnt in size_hist.items() if sz >= 4)

    lines = [
        f"# {schema_name}（{schema_id}）构建审计报告（`{build_version}`）",
        "",
        "## 1. 词库构成",
        f"- **全量条目数（含 1~3 码简码与 4 码单字）**：`{n + meta['short_single']:,}` 条",
        f"- **多字词总量**：`{n:,}` 条",
        f"  - 底表锁定 4 码词（含原版 4 码首选与次选）：`{meta['off_locked']:,}` 条",
        f"  - 底表 4 码次选滑落 5 码：`{meta['off_moved_5']:,}` 条",
        f"  - 底表 2 码简词冗余补 5 码（原 2 码保留）：`{meta['short_2c_5c']:,}` 条",
        f"  - 扩展词保留：`{meta['ext_4'] + meta['ext_5']:,}` / 候选 `{meta['ext_total']:,}` 条（补空 4 码 `{meta['ext_4']:,}` / 5 码 `{meta['ext_5']:,}`）",
        *(
            [f"  - 5 码纯空槽外挂扩展词（0 新增重码）：`{meta['ext_5_empty_only']:,}` 条"]
            if meta.get("ext_5_empty_only", 0) > 0
            else []
        ),
        f"  - 第 3 选高频豁免（词频 ≥ `{meta['min_5c_third_weight']:,}`）：救回 `{meta['rescued_3rd']:,}` 条常用词",
        f"  - 5 码溢出剪枝：满槽裁掉 `{meta['dropped_cap']:,}` 条，低频（`< {meta['min_5c_secondary_weight']:,}`）裁掉 `{meta['dropped_low']:,}` 条",
        "",
        "## 2. 核心重码率与码长指标",
        "| 指标 | 实测结果 |",
        "| :--- | ---: |",
        f"| 唯一编码数 | {u:,} |",
        f"| 全库多字词静态选重率 `(N - U) / N` | **{dup_rate:.2f}%**（重码词条 {n - u:,}） |",
        f"| 涉及重码词占比 | {in_col_words / n * 100:.2f}%（{in_col_words:,} 词） |",
        f"| 重码编码分布 | 2重 {s2:,} 码 / 3重 {s3:,} 码 / 4重+ {s4p} 码 |",
        f"| 词频加权选重率 | **{w_dup_rate:.2f}%** |",
        f"| 静态平均码长 / 词频加权平均码长 | {avg_len_s:.2f} 码 / **{avg_len_w:.2f} 码** |",
        "",
        "## 3. 分码长明细",
        "| 码长段 | 词条数（占比） | 唯一编码数 | 该段静态选重率 |",
        "| :--- | ---: | ---: | ---: |",
    ]
    for L in (4, 5):
        b = by_len[L]
        ln, lu = sum(len(v) for v in b.values()), len(b)
        ldup = (ln - lu) / ln * 100 if ln else 0.0
        lines.append(f"| {L} 码段 | {ln:,} ({ln / n * 100:.1f}%) | {lu:,} | **{ldup:.2f}%** |")

    col5 = [
        (code, sorted(v, key=lambda x: x[1], reverse=True))
        for code, v in by_len[5].items()
        if len(v) >= 2
    ]
    col5.sort(key=lambda x: x[1][1][2], reverse=True)
    lines.extend(["", "## 4. 5 码段高频重码抽样（Top 10）", ""])
    for code, items in col5[:10]:
        sample = "、".join(f"{w}({stat_wt:,})" for w, _, stat_wt in items[:4])
        lines.append(f"- `{code}`：{sample}")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="五形（wuxing）纯 5 码大词库构建脚本")
    parser.add_argument("--config", default="config.json", help="配置文件路径")
    parser.add_argument("--version", default="", help="自定义构建版本号（默认自动生成时间戳版本号）")
    parser.add_argument("--mirror", default="", help="GitHub 加速镜像前缀（也可通过环境变量 MIRROR 设置）")
    parser.add_argument("--fetch-only", action="store_true", help="仅下载基础底表至 official/ 后退出")
    parser.add_argument("--force-fetch", action="store_true", help="强制重新下载基础底表")
    parser.add_argument("--max-5c-candidates", type=int, default=None, help="5 码常规候选上限（默认 2）")
    parser.add_argument("--min-5c-secondary-weight", type=int, default=None, help="5 码第 2 选词频门槛（默认 1000）")
    parser.add_argument("--min-5c-third-weight", type=int, default=None, help="5 码第 3 选高频豁免门槛（默认 5000，0 为关闭）")
    parser.add_argument("--release", action="store_true", help="构建完成后同步打包 dist/release/ 发布压缩包")
    args = parser.parse_args()

    cfg_path = Path(args.config) if Path(args.config).is_absolute() else (ROOT_DIR / args.config)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    rules = cfg["rules"]

    mirror = args.mirror or os.environ.get("MIRROR", "")
    ensure_official_tables(cfg, mirror=mirror, force=args.force_fetch)
    if args.fetch_only:
        print("[完成] 基础底表已就绪。")
        return

    schema_id = cfg.get("schema_id", "wuxing")
    schema_name = cfg.get("schema_name", "五形")
    build_version = args.version or datetime.now().strftime("%Y.%m.%d.%H%M")
    max_code_length = rules.get("max_code_length", 5)
    fill_4c = rules.get("fill_empty_4c", True)
    add_2c_to_5c = rules.get("add_2c_words_to_5c", True)
    max_5c_cand = args.max_5c_candidates if args.max_5c_candidates is not None else rules.get("max_5c_candidates", 2)
    min_5c_wt = args.min_5c_secondary_weight if args.min_5c_secondary_weight is not None else rules.get("min_5c_secondary_weight", 1000)
    min_5c_third_wt = args.min_5c_third_weight if args.min_5c_third_weight is not None else rules.get("min_5c_third_weight", 5000)
    true_freq_5c = rules.get("true_freq_sort_5c", True)

    first_shape, char_sp, char_sps = load_single_char_table(
        ROOT_DIR / cfg["official"]["single_char"],
        extra_paths=[
            ROOT_DIR / cfg["official"]["primary"],
            ROOT_DIR / cfg["official"]["secondary"],
        ],
    )
    short_and_single, short_2c_words, off_4c_locked, off_4c_col, occupied_4c, official_pair_set, ref_weights = load_official_tables(cfg, first_shape)
    ext_dict_paths = list(cfg["ext_dicts"])
    for opt_p in cfg.get("optional_ext_dicts", []):
        p = Path(opt_p) if Path(opt_p).is_absolute() else (ROOT_DIR / opt_p)
        if p.exists():
            ext_dict_paths.append(opt_p)
    sp_freq = defaultdict(Counter)
    ext_items = load_ext_dicts(ext_dict_paths, first_shape, char_sp, official_pair_set, ref_weights, sp_freq=sp_freq)
    # 按扩展词库真实读音词频重排同字多音顺位，避免 flypydz 字母序导致同声母多音字误选生僻音（如 程度: 度 do→du）
    for ch, sps in char_sps.items():
        if len(sps) > 1 and ch in sp_freq:
            sps.sort(key=lambda s: sp_freq[ch][s], reverse=True)
            char_sp[ch] = sps[0]

    word_entries = []
    pool_5c = defaultdict(list)
    dropped_cap, dropped_low = [], []

    meta = {
        "off_locked": 0,
        "off_moved_5": 0,
        "short_2c_5c": 0,
        "ext_total": len(ext_items),
        "ext_4": 0,
        "ext_5": 0,
        "ext_5_empty_only": 0,
        "rescued_3rd": 0,
        "dropped_cap": 0,
        "dropped_low": 0,
        "min_5c_secondary_weight": min_5c_wt,
        "min_5c_third_weight": min_5c_third_wt,
        "short_single": len(short_and_single),
    }

    for w, c, rime_wt in off_4c_locked:
        word_entries.append((w, c, rime_wt))
        meta["off_locked"] += 1

    for w, c4 in off_4c_col:
        c5 = c4 + first_shape[w[0]]
        wt = ref_weights.get(w, 8000) if true_freq_5c else max(ref_weights.get(w, 8000), 8000)
        pool_5c[c5].append((w, wt, True))
        meta["off_moved_5"] += 1

    for (w, c4), (s1, wt) in ext_items:
        if fill_4c and c4 not in occupied_4c:
            occupied_4c.add(c4)
            word_entries.append((w, c4, wt))
            meta["ext_4"] += 1
        else:
            pool_5c[c4 + s1].append((w, wt, False))

    if add_2c_to_5c:
        words_with_45c = {w for w, c, _ in word_entries if len(c) >= 4}
        words_with_45c.update(w for items in pool_5c.values() for w, _, _ in items)
        seen_2c_added = set()
        for w, c2, base_wt in short_2c_words:
            if w in words_with_45c or w[0] not in first_shape:
                continue
            c4 = resolve_c4_with_short_hint(w, c2, char_sp, char_sps)
            if not c4:
                continue
            c5 = c4 + first_shape[w[0]]
            if (w, c5) in seen_2c_added:
                continue
            seen_2c_added.add((w, c5))
            fallback_wt = 500000 if base_wt >= 1000000 else 200000
            wt = ref_weights.get(w, fallback_wt)
            pool_5c[c5].append((w, wt, "2c"))

    for c5, items in pool_5c.items():
        if true_freq_5c:
            items.sort(key=lambda x: (x[1], x[2] is True), reverse=True)
        else:
            items.sort(key=lambda x: (x[2] is True, x[1]), reverse=True)

        kept = []
        for idx, (w, wt, tag) in enumerate(items):
            is_off = tag is True
            if idx == 0 or is_off:
                kept.append((w, wt, tag))
            elif (max_5c_cand == 0 or len(kept) < max_5c_cand) and wt >= min_5c_wt:
                kept.append((w, wt, tag))
            elif min_5c_third_wt > 0 and max_5c_cand > 0 and len(kept) == max_5c_cand and wt >= min_5c_third_wt:
                kept.append((w, wt, tag))
                if tag is False:
                    meta["rescued_3rd"] += 1
            else:
                ks = " / ".join(f"{x[0]}({x[1]:,})" for x in kept)
                if wt >= min_5c_wt:
                    dropped_cap.append((w, c5, wt, ks))
                else:
                    dropped_low.append((w, c5, wt, ks))

        for w, wt, tag in kept:
            word_entries.append((w, c5, wt))
            if tag is False:
                meta["ext_5"] += 1
            elif tag == "2c":
                meta["short_2c_5c"] += 1

    empty_only_paths = cfg.get("ext_dicts_5c_empty_only", [])
    if empty_only_paths:
        existing_5c_codes = {c for _, c, _ in word_entries if len(c) == 5}
        existing_all_words = {w for w, _, _ in word_entries} | {w for w, _, _ in short_and_single}
        extra_items = load_ext_dicts(empty_only_paths, first_shape, char_sp, official_pair_set, ref_weights)
        for (w, c4), (s1, wt) in extra_items:
            if w in existing_all_words:
                continue
            c5 = c4 + s1
            if c5 in existing_5c_codes:
                continue
            existing_5c_codes.add(c5)
            existing_all_words.add(w)
            word_entries.append((w, c5, wt))
            meta["ext_5_empty_only"] += 1

    meta["dropped_cap"] = len(dropped_cap)
    meta["dropped_low"] = len(dropped_low)

    word_entries.sort(key=lambda x: (len(x[1]), x[1], -x[2]))
    full_entries = sorted(short_and_single + word_entries, key=lambda x: (len(x[1]), x[1], -x[2]))

    for target in cfg["targets"]:
        out_path = ROOT_DIR / target["output"]
        header = target.get("header", "").format(build_version=build_version)
        entries_to_write = full_entries if target.get("include_short_and_single", True) else word_entries
        write_target(out_path, entries_to_write, target["template"], target.get("newline", "\n"), header)
        print(f"[导出] {target['output']} ({len(entries_to_write):,} 条)")

    schema_path = ROOT_DIR / f"dist/rime/{schema_id}.schema.yaml"
    schema_path.parent.mkdir(parents=True, exist_ok=True)
    schema_path.write_text(
        RIME_SCHEMA_TEMPLATE.format(
            schema_id=schema_id,
            schema_name=schema_name,
            build_version=build_version,
            max_code_length=max_code_length,
            auto_select="true" if rules.get("auto_select", True) else "false",
            enable_completion="true" if rules.get("enable_completion", False) else "false",
        ),
        encoding="utf-8",
    )
    print(f"[导出] dist/rime/{schema_id}.schema.yaml")

    lua_src_dir = ROOT_DIR / "lua"
    lua_dst_dir = ROOT_DIR / "dist/rime/lua"
    lua_files = []
    if lua_src_dir.exists():
        lua_dst_dir.mkdir(parents=True, exist_ok=True)
        for src in sorted(lua_src_dir.glob("*.lua")):
            dst = lua_dst_dir / src.name
            shutil.copy2(src, dst)
            lua_files.append(f"lua/{src.name}")
            print(f"[导出] dist/rime/lua/{src.name}")

    dropped_cap_path = ROOT_DIR / "dist/dropped_rank3plus.txt"
    if dropped_cap:
        dropped_cap.sort(key=lambda x: x[2], reverse=True)
        with dropped_cap_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("词语\t5码\t词频\t已保留前选\n")
            for w, c5, wt, ks in dropped_cap:
                f.write(f"{w}\t{c5}\t{wt}\t{ks}\n")
    elif dropped_cap_path.exists():
        dropped_cap_path.unlink()

    dropped_low_path = ROOT_DIR / "dist/dropped_overflow_low.txt"
    if dropped_low:
        dropped_low.sort(key=lambda x: x[2], reverse=True)
        with dropped_low_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("词语\t5码\t词频\t已保留词\n")
            for w, c5, wt, ks in dropped_low:
                f.write(f"{w}\t{c5}\t{wt}\t{ks}\n")
    elif dropped_low_path.exists():
        dropped_low_path.unlink()

    report = generate_report(word_entries, meta, schema_name, schema_id, build_version, ref_weights=ref_weights)
    (ROOT_DIR / "dist/report.md").write_text(report, encoding="utf-8")
    print("[报告] dist/report.md 已生成\n")
    print(report)

    if args.release:
        rel_dir = ROOT_DIR / "dist/release"
        rel_dir.mkdir(parents=True, exist_ok=True)
        install_txt = (
            f"{schema_name} ({schema_id}) Rime 跨平台安装说明\n\n"
            "适用平台：macOS 鼠须管 (Squirrel) / Windows 小狼毫 (Weasel) / Linux fcitx5-rime / Android 同文 (Trime)\n\n"
            "安装步骤：\n"
            f"1. 将 {schema_id}.schema.yaml、{schema_id}.dict.yaml 与 lua/ 目录复制到 Rime 用户配置目录：\n"
            "   - macOS 鼠须管：~/Library/Rime/\n"
            "   - Windows 小狼毫：%APPDATA%\\Rime\\\n"
            "   - Linux fcitx5-rime：~/.local/share/fcitx5/rime/\n"
            "2. 在 default.custom.yaml 的 schema_list 下追加：\n"
            f"   - schema: {schema_id}\n"
            f"3. 点击「重新部署 (Deploy)」，切换至「{schema_name}」即可。\n\n"
            "按键与扩展说明：\n"
            "- 空格首选（5码唯一自动上屏） / 分号 ; 第 2 选 / 单引号 ' 第 3 选 / Tab 清屏\n"
            "- 内置 Lua 扩展（不覆盖 rime.lua）：orq 日期 / osj 时间 / oxq 星期\n"
            f"- 自定义短语：在 Rime 用户目录新建 {schema_id}_user.txt（内容<Tab>编码<Tab>权重）即可生效\n"
            "- 如需挂载个人 Lua 脚本或复用 flypy_user，可在用户目录新建 wuxing.custom.yaml 通过 patch 覆盖\n"
        )
        (ROOT_DIR / "dist/rime/README_INSTALL.txt").write_text(install_txt, encoding="utf-8")
        with zipfile.ZipFile(rel_dir / f"{schema_id}-rime.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            for fn in [f"{schema_id}.schema.yaml", f"{schema_id}.dict.yaml", "README_INSTALL.txt"] + lua_files:
                zf.write(ROOT_DIR / "dist/rime" / fn, fn)
        with zipfile.ZipFile(rel_dir / f"{schema_id}-tables.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            for p in sorted((ROOT_DIR / "dist/tables").glob("*.txt")):
                zf.write(p, p.name)
        print(f"[发布包] dist/release/{schema_id}-rime.zip & dist/release/{schema_id}-tables.zip 已生成")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(f"[错误] {e}", file=sys.stderr)
        sys.exit(1)
