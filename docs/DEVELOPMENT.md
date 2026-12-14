# 开发、构建与词库维护指南

本文档面向开发者与词库维护者，记录五形（`wuxing`）的编码规则、实测审计指标、本地构建方法以及 AI 词库标记资产的离线复导流程。

---

## 一、最新实测构建指标

| 指标 | 实测结果 |
| :--- | ---: |
| 全量词条数（含 1~3 码简码与 4 码单字） | **271,716 条**（去重 262,254 词/字） |
| 多字词总量 | **253,206 条**（底表 52,902 + 2码补5码 76 + 主扩展 157,032 + 5码空槽捞回 43,196） |
| 4 码段静态选重率 | **1.07%**（100% 保持原版 4 码 2 重次选，0 新增重码） |
| 5 码段静态选重率 | **4.85%**（2 重 7,136 码 / 3 重 385 码 / 4 重+ 0 码） |
| 全库多字词静态选重率 `(N - U) / N` | **3.12%** |
| 词频加权选重率 | **2.30%** |
| 静态平均码长 / 词频加权平均码长 | 4.54 码 / **4.22 码** |

---

## 二、核心编码与剪枝规则（`config.json`）

1. **原版底表绝对锁定（`move_official_4c_collisions_to_5c: false`）**：
   - 完整保留 `flypydz`、`flypy.primary`、`flypy.secondary`、`flypy.three` 的 1~4 码编码与原始顺位；
   - 通过分级权重（`primary > three > secondary`）确保次选单字不会抢占首选 4 码词；
   - 单字首形提取合并了 4 码与 3 码单字表，覆盖率 100%（8,415 / 8,415），支持多音词与 CJK 扩展区（Ext A–H）汉字。
2. **2 码简词 5 码冗余兜底（`add_2c_words_to_5c: true`）**：
   - 对 76 个缺 4/5 码全码的官方 2 码高频词，在原封不动保留 2 码的同时额外生成 5 码兜底编码。
3. **主扩展词库两级留删（`ext_dicts`）**：
   - 空 4 码槽位优先由高频扩展词填补，其余扩展词落入 5 码并按雾凇真实词频排序；
   - 5 码槽位第 2 选词频门槛 `≥ 1,000`，第 3 选高频豁免门槛 `≥ 5,000`，彻底剔除 4 重及以上噪音。
4. **5 码纯空槽外挂扩展（`ext_dicts_5c_empty_only`）**：
   - 仅写入 5 码空间中尚未被占用的空槽位，**绝不触碰 1~4 码，也绝不新增任何 5 码重码**。

---

## 三、本地构建、自检与发版

仓库仅依赖 Python 3 标准库，无需安装任何第三方包。首次构建会自动拉取基础底表至 `official/`（已加入 `.gitignore`）：

```bash
# 自动拉取底表并构建词库、方案与审计报告（输出至 dist/）
make build

# 如国内访问 GitHub raw 较慢，可指定镜像前缀
make build MIRROR=https://ghfast.top/

# 运行格式、防退化与核心编码自检
make check

# 打包发布用压缩包（dist/release/wuxing-rime.zip & wuxing-tables.zip）
make release

# 清理构建产物（make distclean 会一并清理 official/ 底表缓存）
make clean
```

**自动化发版**：推送至 `main` 分支且改动命中 `ext_dicts/**`、`lua/**`、`config.json` 或 `scripts/build.py` 时，[release.yml](../.github/workflows/release.yml) 会自动拉取底表、执行 `make release`（含 `make check`）并发布新的 GitHub Release。

---

## 四、AI 标记资产与零成本离线重导

仓库将之前调用 **`qwen4-max`** 完成的 **108,465 条**细粒度语义分桶结果持久化为纯文本资产 [`ext_dicts/qwen4_max_labels.tsv`](../ext_dicts/qwen4_max_labels.tsv)，避免重复消耗 API 费用：

- **数据来源**：`iDvel/rime-ice` `base.dict.yaml` 中词频 `> 100`、未在原主词库中且对应 5 码槽为空的多字词。
- **列结构**：`word<Tab>pinyin<Tab>c5<Tab>weight<Tab>label`（自带校对拼音、5 码与词频，完全自包含）。
- **分桶定义与分布**：
  - `A`（高质量通用词）：`20,205` 条
  - `B`（专业/领域术语）：`11,578` 条
  - `C`（人名/地名/机构/作品）：`11,872` 条
  - `D`（松散短语/句子片段，默认舍弃）：`61,674` 条
  - `E`（噪声/错词，默认舍弃）：`3,136` 条

### 离线重新导出外挂词库（无需再调 API）

随时可按不同筛选条件秒级重新生成 `ext_dicts/rescued_5c_only.dict.yaml`：

```bash
# 默认：导出 A + B + C（43,196 条，同 5 码空槽仅留最高频 1 条，严格 0 新增重码）
python3 scripts/rescue_5c.py export \
  --from-asset ext_dicts/qwen4_max_labels.tsv \
  --keep A,B,C \
  --output ext_dicts/rescued_5c_only.dict.yaml

# 例如：只想保留更精简的 A + B，且限制词长 ≤ 4 字、词频 > 200
python3 scripts/rescue_5c.py export \
  --from-asset ext_dicts/qwen4_max_labels.tsv \
  --keep A,B --min-weight 200 --max-len 4 \
  --output ext_dicts/rescued_5c_only.dict.yaml
```

如需对新的上游词源重新做增量筛选和 AI 打标，可依次运行 `scripts/rescue_5c.py prepare` 与 `scripts/rescue_5c.py label`（支持任意 OpenAI 兼容接口、断点续跑与 `--max-tokens` 预算保护）。

---

## 五、目录结构

```text
wuxing/
├── .github/workflows/release.yml        # GitHub Actions 自动构建、自检与发版工作流
├── .gitignore                           # 忽略 dist/ 产物、official/ 底表缓存与个人 Trime/ 目录
├── LICENSE                              # GNU GPL-3.0 开源协议
├── Makefile                             # 本地构建、底表拉取、校验与打包入口
├── README.md                            # 面向终端用户的介绍与安装指南
├── config.json                          # 编码规则、剪枝阈值、底表地址与导出目标
├── docs/
│   └── DEVELOPMENT.md                   # 本文档（开发、指标审计与 AI 资产维护）
├── ext_dicts/
│   ├── rime_ice_ai_filtered.dict.yaml   # 主扩展词库（雾凇基础词库初轮 AI 精校）
│   ├── qwen4_max_labels.tsv             # 108,465 条 qwen4-max 五桶标注资产（可离线重导）
│   ├── rescued_5c_only.dict.yaml        # 由标注资产导出的 5 码纯空槽扩展词库（A+B+C）
│   └── ref_weights.tsv                  # 雾凇参考词频（用于 5 码槽位真实词频排序）
├── lua/
│   └── wuxing_date.lua                  # 日期/时间/星期 Lua 翻译器（orq/osj/oxq）
└── scripts/
    ├── build.py                         # 零依赖纯 5 码构建脚本（含自动拉取底表）
    └── rescue_5c.py                     # 5 码纯空槽捞词、AI 并发打标与离线重导工具
```
