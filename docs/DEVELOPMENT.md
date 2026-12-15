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

# 本地一键构建 + 同步到 ~/Library/Rime/ + 自动触发鼠须管 Squirrel --reload
make deploy

# 一并 adb push 词库到已连接的安卓手机（Trime）
make deploy-android

# 清理构建产物（make distclean 会一并清理 official/ 底表缓存）
make clean
```

**自动化发版**：推送至 `main` 分支且改动命中 `ext_dicts/**`、`lua/**`、`config.json` 或 `scripts/build.py` 时，[release.yml](../.github/workflows/release.yml) 会自动拉取底表、执行 `make release`（含 `make check`）并发布新的 GitHub Release。

---

## 四、日常快捷造词、暂存审核与 Raycast 插件

日常打字发现漏词时，可以通过 **Raycast Script Commands** 或终端命令快速暂存、本地即刻试打，攒够一批审核后再一键合入主词库：

### 1. 接入 Raycast（一次性配置）
打开 **Raycast Settings → Extensions → Script Commands → Add Directories**，选择本仓库下的 `raycast/` 目录，即可获得 3 条快捷命令：
- **`五形加词`**（`raycast/wuxing-add-word.py`）：输入中文词（多音字可选填第 2 参数拼音）→ 自动推算拼音与 4/5 码 → 写入暂存文件 `ext_dicts/pending_words.dict.yaml` → 自动重建并触发 `Squirrel --reload` 立即生效；
- **`五形查看待审词`**（`raycast/wuxing-pending-list.py`）：列表展示当前暂存词库与编码/重码预览；
- **`五形合并临时词库并部署`**（`raycast/wuxing-merge-deploy.py`）：将暂存词去重合入 `ext_dicts/custom_additions.dict.yaml`，删除临时文件，并重新构建与触发鼠须管部署。

### 2. 终端命令行与 Makefile 规则
```bash
# 添加新词到临时暂存词库（ext_dicts/pending_words.dict.yaml，已加入 .gitignore）
python3 scripts/add_word.py add 某个新词 --deploy
# 多音字可手动指定拼音（也可重新执行覆盖暂存中的旧读音）
python3 scripts/add_word.py add 银行卡 --pinyin "yin hang ka" --deploy

# 查看当前待审核的临时词条与编码预览
make pending

# 审核无误后：合并到 ext_dicts/custom_additions.dict.yaml → 删除临时词库 → 本地构建部署并自检
make merge
```

> `ext_dicts/pending_words.dict.yaml` 已加入 `.gitignore`，未审核前绝不会误提交；本地构建时 `scripts/build.py` 会自动读取它以便立即试打，CI 构建时不存在则静默跳过。

---

## 五、AI 标记资产与零成本离线重导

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

## 六、目录结构

```text
wuxing/
├── .github/workflows/release.yml        # GitHub Actions 自动构建、自检与发版工作流
├── .gitignore                           # 忽略 dist/、official/、Trime/ 与临时暂存词库
├── LICENSE                              # GNU GPL-3.0 开源协议
├── Makefile                             # 本地构建、校验、暂存合并、自动部署与打包入口
├── README.md                            # 面向终端用户的介绍与安装指南
├── config.json                          # 编码规则、剪枝阈值、底表地址与导出目标
├── docs/
│   └── DEVELOPMENT.md                   # 本文档（开发、指标审计、造词流与 AI 资产维护）
├── ext_dicts/
│   ├── rime_ice_ai_filtered.dict.yaml   # 主扩展词库（雾凇基础词库初轮 AI 精校）
│   ├── custom_additions.dict.yaml       # 人工精选补充词库（由 make merge 从临时库合入）
│   ├── qwen4_max_labels.tsv             # 108,465 条 qwen4-max 五桶标注资产（可离线重导）
│   ├── rescued_5c_only.dict.yaml        # 由标注资产导出的 5 码纯空槽扩展词库（A+B+C）
│   └── ref_weights.tsv                  # 雾凇参考词频（用于 5 码槽位真实词频排序）
├── lua/
│   └── wuxing_date.lua                  # 日期/时间/星期 Lua 翻译器（orq/osj/oxq）
├── raycast/
│   ├── wuxing-add-word.py               # Raycast：五形加词（暂存 + 重建 + Squirrel 部署）
│   ├── wuxing-pending-list.py           # Raycast：查看待审核临时词库
│   └── wuxing-merge-deploy.py           # Raycast：合并临时词库、清空并部署
└── scripts/
    ├── add_word.py                      # 快捷造词、暂存审核、合并主词库与自动部署 CLI
    ├── build.py                         # 零依赖纯 5 码构建脚本（含自动拉取底表）
    └── rescue_5c.py                     # 5 码纯空槽捞词、AI 并发打标与离线重导工具
```
