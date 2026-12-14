#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五形（wuxing）5 码纯空槽捞词与 AI 分桶审核流水线（零第三方依赖）

三步用法：
  1. 预筛（回连雾凇 base.dict.yaml，只取 wt > 100 且 5 码完全空槽，规则分桶）：
     python3 scripts/rescue_5c.py prepare --base /path/to/base.dict.yaml --min-weight 100

  2. AI 细粒度打标签（OpenAI 兼容接口，支持阿里云百炼 / DeepSeek / Gemini，自带断点续跑）：
     export OPENAI_API_KEY="sk-xxx"
     # 先试跑 600 条看打标质量：
     python3 scripts/rescue_5c.py label --base-url https://dashscope.aliyuncs.com/compatible-mode/v1 --model qwen-plus --limit 600
     # 满意后去掉 --limit 跑全量（自动断点续跑）：
     python3 scripts/rescue_5c.py label --base-url https://dashscope.aliyuncs.com/compatible-mode/v1 --model qwen-plus --workers 8

  3. 导出分桶 Review 列表 & 外挂 5 码空槽扩展词库：
     python3 scripts/rescue_5c.py export --keep A,B --output ext_dicts/rescued_5c_only.dict.yaml
"""

import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import build  # noqa: E402

DEFAULT_WORK_DIR = ROOT_DIR / "dist/rescue_5c"
RIME_ICE_BASE_URL = "https://raw.githubusercontent.com/iDvel/rime-ice/main/cn_dicts/base.dict.yaml"

LOOSE_CHARS = set("的了着过吗么呢吧啊呀哦哪啥嘛呗")
PRON_START = (
    "我", "你", "他", "她", "它", "这", "那", "咱", "您",
    "也", "又", "还", "很", "太", "挺", "都", "就", "只", "才", "却",
    "把", "被", "给", "跟", "让", "从", "往", "向", "在", "于",
)
ENTITY_END = (
    "省", "市", "县", "区", "镇", "村", "乡", "路", "街", "街道",
    "医院", "大学", "学院", "中学", "小学", "公司", "集团", "银行",
    "协会", "委员会", "出版社", "电视台", "政府",
)

SYSTEM_PROMPT = """你是中文输入法（五形 5 码大词库版）的词库审核专家。请为输入的编号词条逐一打 1 个单字母标签（A/B/C/D/E），判断其是否适合作为【单个整体输入单元】填入 5 码空槽：
- A：标准常用独立词、成语、固定书面搭配、高频复合名词/固定动宾词（如：注册时间、有关规定、一笔巨款、做出判断、大幅削减、电影情节、边界谈判、美满生活、紧急联系、保本价格、体验模式）
- B：专业术语与行业领域词（如：固件库、控制组、呈阴性、地址传递、程序分析、系统控制、综合查询、试验温度、重新拨号、交易清淡、高液位）
- C：专有名词：人名、地名、品牌、机构、作品名（如：庆铃汽车、胡志忠、唐青容、石斌、缚骨清姬、正官庄杯）
- D：松散短语、临时语法拼接、口语切片（如：有不、是一个、特别是、基础上、一定要、个月、发表于、收到后、是我、有一个、是对、或是、人在、是很、但在、是从、而在、但我、中有、能在、年来、不承担、与他、所占、人有、现在已经、是多少、要加、会发、台设备、臣服在、污染到、去河南、乱弄）
- E：无意义切词残片、生僻冷门字组合、错别字、低俗脏话（如：下纲、帮帮主、猛肏、吃血、纷她）

严格按每行「序号 字母」输出（如：1 A），不要重复词语，不要输出任何多余解释。"""


def ensure_base_dict(base_arg: str, work_dir: Path, mirror: str = "") -> Path:
    if base_arg:
        p = Path(base_arg)
        if not p.exists():
            raise FileNotFoundError(f"找不到 base.dict.yaml: {p}")
        return p
    dst = work_dir / "base.dict.yaml"
    if dst.exists() and dst.stat().st_size > 0:
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    prefix = mirror.strip()
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    url = f"{prefix}{RIME_ICE_BASE_URL}" if prefix else RIME_ICE_BASE_URL
    print(f"[下载] {dst} <- {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; wuxing-rescue/1.0)"})
    tmp = dst.with_suffix(".tmp")
    with urllib.request.urlopen(req, timeout=60) as resp:
        tmp.write_bytes(resp.read())
    tmp.replace(dst)
    print(f"[完成] {dst} ({dst.stat().st_size:,} bytes)")
    return dst


def write_tsv(path: Path, rows: list):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("word\tpinyin\tc5\tweight\n")
        for w, py, c5, wt in rows:
            f.write(f"{w}\t{py}\t{c5}\t{wt}\n")


def cmd_prepare(args):
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    base_path = ensure_base_dict(args.base, work_dir, mirror=args.mirror)

    dict_path = ROOT_DIR / "dist/rime/wuxing.dict.yaml"
    if not dict_path.exists():
        raise FileNotFoundError("请先运行 `python3 scripts/build.py` 生成 dist/rime/wuxing.dict.yaml")

    lines = dict_path.read_text(encoding="utf-8").splitlines()
    existing_words = set()
    occupied_5c = set()
    for l in lines[lines.index("...") + 1:]:
        parts = l.split("\t")
        if len(parts) >= 2:
            existing_words.add(parts[0])
            if len(parts[1]) == 5:
                occupied_5c.add(parts[1])

    first_shape, _, _ = build.load_single_char_table(
        ROOT_DIR / "official/flypydz.dict.yaml",
        [ROOT_DIR / "official/flypy.primary.dict.yaml", ROOT_DIR / "official/flypy.secondary.dict.yaml"],
    )

    filter_set = None
    if args.input_words:
        filter_set = {
            l.strip().split("\t")[0]
            for l in Path(args.input_words).read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")
        }

    by_c5 = defaultdict(list)
    seen_total = 0
    for parts in build.iter_dict_lines(base_path):
        if len(parts) < 3:
            continue
        w = parts[0].strip()
        if filter_set is not None and w not in filter_set:
            continue
        if len(w) < 2 or not build.CJK_RE.match(w):
            continue
        if w in existing_words or w[0] not in first_shape:
            continue
        wt_s = parts[2].strip()
        if not wt_s.isdigit():
            continue
        wt = int(wt_s)
        if wt <= args.min_weight:
            continue
        py = parts[1].strip().lower()
        pys = py.split()
        if len(pys) != len(w):
            continue
        sp = [build.pinyin_to_flypy(p) for p in pys]
        if any(x is None for x in sp):
            continue
        c4 = build.encode_word_4_from_sp(sp)
        if not c4:
            continue
        c5 = c4 + first_shape[w[0]]
        if c5 in occupied_5c:
            continue
        seen_total += 1
        by_c5[c5].append((w, py, wt))

    winners = []
    for c5, items in by_c5.items():
        items.sort(key=lambda x: (-x[2], len(x[0]), x[0]))
        winners.append((items[0][0], items[0][1], c5, items[0][2]))
    winners.sort(key=lambda x: (-x[3], len(x[0]), x[0]))

    buckets = defaultdict(list)
    for item in winners:
        w, py, c5, wt = item
        if len(w) >= 5:
            buckets["long_5plus"].append(item)
        elif any(ch in LOOSE_CHARS for ch in w) or w.startswith(PRON_START):
            buckets["loose_phrase"].append(item)
        elif w.endswith(ENTITY_END):
            buckets["entity"].append(item)
        else:
            buckets["clean_2_4"].append(item)

    write_tsv(work_dir / "clean_2_4.tsv", buckets["clean_2_4"])
    write_tsv(work_dir / "rule_dropped_loose.tsv", buckets["loose_phrase"])
    write_tsv(work_dir / "rule_dropped_entity.tsv", buckets["entity"])
    write_tsv(work_dir / "rule_dropped_long5p.tsv", buckets["long_5plus"])

    print(f"[完成] 5 码空槽预筛（wt > {args.min_weight}）")
    print(f"  命中空槽词条（含槽内冲突）：{seen_total:,}")
    print(f"  唯一空 5 码胜出词条：{len(winners):,}")
    print(f"  - clean_2_4.tsv          : {len(buckets['clean_2_4']):,} 条（送 AI 打标主力池）")
    print(f"  - rule_dropped_loose.tsv : {len(buckets['loose_phrase']):,} 条（规则预筛：虚词/代词短语）")
    print(f"  - rule_dropped_entity.tsv: {len(buckets['entity']):,} 条（规则预筛：地名/机构后缀）")
    print(f"  - rule_dropped_long5p.tsv: {len(buckets['long_5plus']):,} 条（规则预筛：5 字及以上）")


LINE_LABEL_RE = re.compile(r"^\s*(\d+)\s*[:：.,\-\s]+\s*([ABCDE])\b", re.I)


def call_llm_batch(words: list, base_url: str, api_key: str, model: str, enable_thinking: bool = False, timeout: int = 120):
    url = base_url.rstrip("/") + "/chat/completions"
    user_msg = "\n".join(f"{i} {w}" for i, w in enumerate(words, 1))
    payload = {
        "model": model,
        "temperature": 0,
        "enable_thinking": enable_thinking,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    last_err = None
    for attempt in range(1, 7):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"].strip()
            usage = body.get("usage", {})
            out = {}
            for line in content.splitlines():
                m = LINE_LABEL_RE.match(line)
                if m:
                    idx = int(m.group(1))
                    if 1 <= idx <= len(words):
                        out[words[idx - 1]] = m.group(2).upper()
            if len(out) < len(words) * 0.5:
                raise RuntimeError(f"解析条数过少: {len(out)}/{len(words)}, sample={content[:120]!r}")
            return out, usage
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="ignore")[:240]
            except Exception:
                pass
            last_err = f"HTTP {exc.code}: {err_body}"
            if exc.code in (400, 401, 403, 404):
                raise RuntimeError(last_err) from exc
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            wait = float(retry_after) if (retry_after and retry_after.isdigit()) else min(30.0, 2.0 ** attempt)
            time.sleep(wait)
        except Exception as exc:
            last_err = str(exc)
            time.sleep(min(20.0, 1.5 * attempt))
    raise RuntimeError(f"API 请求失败: {last_err}")


def cmd_label(args):
    work_dir = Path(args.work_dir)
    src_path = Path(args.input) if args.input else (work_dir / "clean_2_4.tsv")
    if not src_path.exists():
        raise FileNotFoundError(f"找不到待打标文件: {src_path}，请先运行 prepare")

    api_key = args.api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("DASHSCOPE_API_KEY") or ""
    if not api_key:
        raise RuntimeError("请设置环境变量 OPENAI_API_KEY / DASHSCOPE_API_KEY 或通过 --api-key 传入")

    labels_path = work_dir / "labels.jsonl"
    done = {}
    if labels_path.exists():
        for line in labels_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                done[obj["w"]] = obj["label"]
            except Exception:
                pass

    rows = []
    for line in src_path.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) >= 4:
            wt = int(parts[3])
            if wt > args.min_weight:
                rows.append((parts[0], parts[1], parts[2], wt))

    if args.limit > 0:
        rows = rows[: args.limit]

    todo = [r[0] for r in rows if r[0] not in done]
    print(f"[打标] 模型={args.model} | 总计 {len(rows):,} 条，已完成 {len(rows) - len(todo):,} 条，待处理 {len(todo):,} 条", flush=True)
    if not todo:
        print("[完成] 全部已打标，无需请求 API。")
        return

    batches = [todo[i : i + args.batch_size] for i in range(0, len(todo), args.batch_size)]
    lock = threading.Lock()
    stop_event = threading.Event()
    counter = Counter(done.values())
    finished_words = 0
    failed_batches = 0
    prompt_tok = 0
    comp_tok = 0
    total_tok = 0
    t0 = time.time()

    def worker_fn(batch):
        if stop_event.is_set():
            return None, {}
        return call_llm_batch(batch, args.base_url, api_key, args.model, enable_thinking=args.enable_thinking)

    with labels_path.open("a", encoding="utf-8", newline="\n") as out_f:
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {}
            next_idx = 0
            # 控制在途任务数，避免触及 --max-tokens 后多余提交
            max_inflight = args.workers * 2

            def submit_more():
                nonlocal next_idx
                while next_idx < len(batches) and len(futs) < max_inflight and not stop_event.is_set():
                    f = ex.submit(worker_fn, batches[next_idx])
                    futs[f] = next_idx
                    next_idx += 1

            submit_more()
            completed_batches = 0
            while futs:
                done_futs = []
                for fut in as_completed(list(futs.keys())):
                    done_futs.append(fut)
                    break
                for fut in done_futs:
                    futs.pop(fut)
                    completed_batches += 1
                    try:
                        res, usage = fut.result()
                        if res is not None:
                            with lock:
                                for w, lbl in res.items():
                                    out_f.write(json.dumps({"w": w, "label": lbl, "m": args.model}, ensure_ascii=False) + "\n")
                                    counter[lbl] += 1
                                    finished_words += 1
                                out_f.flush()
                                prompt_tok += int(usage.get("prompt_tokens", 0))
                                comp_tok += int(usage.get("completion_tokens", 0))
                                total_tok += int(usage.get("total_tokens", 0))
                                if args.max_tokens > 0 and total_tok >= args.max_tokens:
                                    stop_event.set()
                                    print(f"[预算保护] 已消耗 {total_tok:,} tokens（达到上限 {args.max_tokens:,}），安全暂停并已保存全部进度！", flush=True)
                    except Exception as exc:
                        failed_batches += 1
                        print(f"[警告] 批次失败 ({exc})", file=sys.stderr, flush=True)

                    if completed_batches % 5 == 0 or completed_batches == len(batches) or stop_event.is_set():
                        elapsed = time.time() - t0
                        dist_str = " ".join(f"{k}:{counter[k]}" for k in ("A", "B", "C", "D", "E"))
                        print(
                            f"[{completed_batches}/{len(batches)} 批 | {elapsed:5.1f}s] "
                            f"新完成={finished_words:,} | tok={total_tok:,} (in={prompt_tok:,}/out={comp_tok:,}) | {dist_str}",
                            flush=True,
                        )
                    submit_more()

    print(
        f"[完成] 写入 {labels_path} | 本轮完成={finished_words:,} 词 | 失败批={failed_batches} | "
        f"消耗 tokens={total_tok:,} (prompt={prompt_tok:,}, completion={comp_tok:,})",
        flush=True,
    )


def cmd_export(args):
    work_dir = Path(args.work_dir)
    by_lbl = defaultdict(list)

    if args.from_asset:
        asset_path = Path(args.from_asset) if Path(args.from_asset).is_absolute() else (ROOT_DIR / args.from_asset)
        if not asset_path.exists():
            raise FileNotFoundError(f"找不到 AI 打标资产文件: {asset_path}")
        for line in asset_path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#") or line.startswith("word\t"):
                continue
            parts = line.split("\t")
            if len(parts) < 5:
                continue
            w, py, c5, wt, lbl = parts[0], parts[1], parts[2], int(parts[3]), parts[4].strip().upper()
            if wt > args.min_weight and (args.max_len <= 0 or len(w) <= args.max_len):
                by_lbl[lbl].append((w, py, c5, wt))
    else:
        src_path = Path(args.input) if args.input else (work_dir / "clean_2_4.tsv")
        labels_path = work_dir / "labels.jsonl"
        if not labels_path.exists():
            raise FileNotFoundError(f"找不到打标结果: {labels_path}，请先运行 label 或使用 --from-asset")

        labels = {}
        for line in labels_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            labels[obj["w"]] = obj["label"]

        for line in src_path.read_text(encoding="utf-8").splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            w, py, c5, wt = parts[0], parts[1], parts[2], int(parts[3])
            lbl = labels.get(w)
            if lbl and wt > args.min_weight and (args.max_len <= 0 or len(w) <= args.max_len):
                by_lbl[lbl].append((w, py, c5, wt))

    work_dir.mkdir(parents=True, exist_ok=True)
    for lbl in ("A", "B", "C", "D", "E"):
        items = sorted(by_lbl[lbl], key=lambda x: (-x[3], len(x[0]), x[0]))
        write_tsv(work_dir / f"review_{lbl}.tsv", items)
        sample = " / ".join(x[0] for x in items[:12])
        print(f"  桶 {lbl}: {len(items):6,} 条 -> {work_dir / f'review_{lbl}.tsv'} | Top: {sample}")

    keep_set = {x.strip().upper() for x in args.keep.split(",") if x.strip()}
    by_c5 = defaultdict(list)
    for lbl in sorted(keep_set):
        for item in by_lbl[lbl]:
            by_c5[item[2]].append(item)

    # 最后一步再按 5 码空槽去重：同空槽仅保留词频最高的 1 个优质词，确保 0 新增重码
    kept = []
    dedup_dropped = 0
    for c5, items in by_c5.items():
        items.sort(key=lambda x: (-x[3], len(x[0]), x[0]))
        kept.append(items[0])
        dedup_dropped += len(items) - 1
    kept.sort(key=lambda x: (-x[3], x[0]))

    out_path = Path(args.output) if Path(args.output).is_absolute() else (ROOT_DIR / args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Rime ext dictionary - 五形 5 码纯空槽捞回候选词库\n")
        f.write(f"# 来源: rime-ice base.dict.yaml | 保留标签: {','.join(sorted(keep_set))} | wt > {args.min_weight}\n")
        f.write("# encoding: utf-8\n---\nname: rescued_5c_only\nversion: \"1.0\"\nsort: by_weight\n...\n")
        for w, py, _, wt in kept:
            f.write(f"{w}\t{py}\t{wt}\n")
    print(f"\n[导出] {out_path} ({len(kept):,} 条，同空槽最终去重裁掉 {dedup_dropped:,} 条，严格 0 新增重码)")
    print("提示：可在 config.json 的 ext_dicts_5c_empty_only 中挂载此文件进行本地灰度测试。")


def main():
    parser = argparse.ArgumentParser(description="五形 5 码纯空槽捞词与 AI 分桶审核工具")
    parser.add_argument("--work-dir", default=str(DEFAULT_WORK_DIR), help="工作输出目录（默认 dist/rescue_5c）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("prepare", help="Step 1: 回连雾凇 base.dict.yaml，筛出 5 码纯空槽并做规则预分桶")
    p1.add_argument("--base", default="", help="本地 base.dict.yaml 路径（留空则自动下载到工作目录）")
    p1.add_argument("--mirror", default="", help="GitHub 下载加速镜像前缀")
    p1.add_argument("--input-words", default="", help="可选：仅限定在某个词列表文件内（如 drop_gemini38.txt）")
    p1.add_argument("--min-weight", type=int, default=100, help="词频下限（严格大于此值，默认 100）")

    p2 = sub.add_parser("label", help="Step 2: 调用 OpenAI 兼容 API 并发打标（支持断点续跑）")
    p2.add_argument("--input", default="", help="待打标 TSV（默认 dist/rescue_5c/clean_2_4.tsv）")
    p2.add_argument("--base-url", default="https://dashscope.aliyuncs.com/compatible-mode/v1", help="API Base URL")
    p2.add_argument("--api-key", default="", help="API Key（默认读环境变量 OPENAI_API_KEY / DASHSCOPE_API_KEY）")
    p2.add_argument("--model", default="qwen-plus", help="模型名称（如 qwen-plus / qwen-turbo / deepseek-chat）")
    p2.add_argument("--batch-size", type=int, default=400, help="每批词条数（默认 400，大幅节省 system prompt tokens）")
    p2.add_argument("--workers", type=int, default=8, help="并发线程数（默认 8）")
    p2.add_argument("--min-weight", type=int, default=100, help="词频下限（默认 100）")
    p2.add_argument("--limit", type=int, default=0, help="仅跑前 N 条试水（0 表示全量）")
    p2.add_argument("--max-tokens", type=int, default=950000, help="单轮最大 token 预算上限（默认 950000，防止超出 1M 免费额度）")
    p2.add_argument("--enable-thinking", action="store_true", help="开启思考模式（默认关闭，关闭可省 5~10 倍 token）")

    p3 = sub.add_parser("export", help="Step 3: 导出 A~E 分桶 Review 表与外挂 5 码空槽词库")
    p3.add_argument("--from-asset", default="", help="直接从持久化 AI 打标资产 TSV 离线重导（如 ext_dicts/qwen4_max_labels.tsv）")
    p3.add_argument("--input", default="", help="原始待打标 TSV（未指定 --from-asset 时使用，默认 dist/rescue_5c/clean_2_4.tsv）")
    p3.add_argument("--keep", default="A,B,C", help="保留哪些标签导出到外挂词库（逗号分隔，默认 A,B,C）")
    p3.add_argument("--min-weight", type=int, default=100, help="导出词频下限（默认 100）")
    p3.add_argument("--max-len", type=int, default=0, help="导出最大词长上限（0 表示不限）")
    p3.add_argument("--output", default="ext_dicts/rescued_5c_only.dict.yaml", help="外挂扩展词库输出路径")

    args = parser.parse_args()
    if args.cmd == "prepare":
        cmd_prepare(args)
    elif args.cmd == "label":
        cmd_label(args)
    elif args.cmd == "export":
        cmd_export(args)


if __name__ == "__main__":
    main()
