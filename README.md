# 五形（wuxing）

小鹤音形大词库版，5 码方案「4 码 + 第 5 码首字首形去重」，兼容小鹤音形编码规则， 非官方第三方开源项目。

> **创作动机**：小鹤音形原版自带词库偏小，日常打字经常遇到很费事的打断——以为词库里肯定有的高频词，顺手打完 4 码却没出现，只能把已输入的编码删掉，再退回单字一个个重打。
>
> 五形想要达到的效果很简单：**只要你直觉认为它是一个高频词，绝大多数情况下都能在最多 5 码内直接打出来**。缘起于 [zerovip/bcsu#5](https://github.com/zerovip/bcsu/issues/5) 中的探讨：在不破坏原版 1~4 码习惯、又不引入大量重码的前提下，通过「100% 兼容原版 1~4 码习惯 + 第 5 码首字首形去重」容纳 20 万+ 常用词——4 码没出现时无需删码回退单字，顺手补敲首字首形（第 5 码）即可出词，兼顾大词库覆盖率与低选重盲打手感。

## 一、方案特点

- **100% 兼容原版 1~4 码习惯**：完整保留基础底表中的 1~3 码简码、4 码单字与 52,902 条原版 4 码首选/次选词及原始顺位，**绝不新增任何 4 码重码**（4 码段仅保留原版 2 重次选，静态选重率 1.07%）；对 76 个缺全码的官方 2 码高频词（如 `按键 / 一直 / 知道 / 小时 / 联系`）在保留原 2 码的同时额外补 5 码冗余兜底；支持多音词与 CJK 扩展区汉字。
- **5 码设计（`4 码音 + 首字首形`）**：空 4 码槽位由高频扩展词填补，其余扩展词统一落入 5 码，并按真实词频降序排顺位：
  - **5 码唯一自动上屏**（占 5 码词 92.9%，无需按空格）；
  - **5 码重码两级留删**：第 2 选词频 `≥ 1,000` 保留（分号 `;` 盲选），第 3 选词频 `≥ 5,000` 高频豁免保留（单引号 `'` 盲选），无 4 重及以上深层噪音。
- **内置轻量日期时间 Lua 扩展**：自带独立模块 `lua/wuxing_date.lua`（`orq` 日期 / `osj` 时间 / `oxq` 星期），通过 `lua_translator@*wuxing_date` 加载，**不覆盖用户原有的 `rime.lua`**。
- **仓库不内置第三方官方码表**：本仓库源码仅维护构建脚本、Lua 模块与 AI 过滤后的开源扩展词库，构建时由脚本自动在线拉取基础单字与词库底表。
- **全平台 Rime 通用**：生成的 `wuxing.schema.yaml`、`wuxing.dict.yaml` 与 `lua/wuxing_date.lua` 在 **macOS（鼠须管）、Windows（小狼毫）、Linux（fcitx5-rime / ibus-rime）与 Android（同文）** 之间 100% 通用；同时附带纯文本码表供百度等第三方输入法使用。
- **自动化发版**：每次更新 `ext_dicts/rime_ice_ai_filtered.dict.yaml` 并推送至主分支，GitHub Actions 会自动拉取底表、校验、打包并发布新的 Release。

## 二、实测指标

| 指标 | 实测结果 |
| :--- | ---: |
| 全量词条数（含简码与单字） | **228,520 条**（多字词 210,010 条） |
| 4 码段静态选重率 | **1.07%**（仅原版 4 码 2 重次选，0 新增重码） |
| 5 码段静态选重率 | **7.08%**（0 组 4 重+） |
| 全库多字词静态选重率 | **3.76%** |
| 词频加权选重率 | **2.38%** |
| 词频加权平均码长 | **4.19 码** |

## 三、快速安装（普通用户直接下载 Release）

前往本仓库右侧 **Releases** 页面下载最新版的 **`wuxing-rime.zip`**（macOS / Windows / Linux / Android 通用）：

1. 解压得到 `wuxing.schema.yaml`、`wuxing.dict.yaml` 与 `lua/wuxing_date.lua`，复制到你的 Rime 用户配置目录：
   - **macOS 鼠须管（Squirrel）**：`~/Library/Rime/`
   - **Windows 小狼毫（Weasel）**：`%APPDATA%\Rime\`
   - **Linux fcitx5-rime**：`~/.local/share/fcitx5/rime/`
2. **必须**在用户目录的 `default.custom.yaml` 的 `schema_list` 中追加五形方案（若已有其他方案，请在原有列表下追加一行，不要覆盖；未写入 `schema_list` 时 Rime 不会编译和显示该方案）：
   ```yaml
   patch:
     schema_list:
       - schema: wuxing
   ```
3. 点击 **重新部署（Deploy）**，切换至 **「五形」** 即可使用。

**按键与扩展说明**：
- **空格**：第 1 选上屏（5 码唯一时自动上屏，无需空格）
- **`;`（分号）**：有候选时选第 2 选；无候选时正常输入中文分号 `；`
- **`'`（单引号）**：第 3 选（高频豁免位）
- **`Tab`**：清空当前编码
- **日期时间**：`orq` 当前日期 / `osj` 当前时间 / `oxq` 当前星期（个人私有 Lua 脚本建议在 `wuxing.custom.yaml` 中通过 `patch` 挂载）
- **小提示**：由于本方案为 5 码方案，4 码词需按空格上屏，原版小鹤 4 码第 5 键顶屏的习惯在 5 码空码时会触发清屏。

如需在其他输入法（如百度输入法）使用，可下载同页面的 `wuxing-tables.zip`。

### 进阶配置：自定义短语、反查与私有 Lua

#### 1. 自定义短语（邮箱、电话、地址等个人词条）

主方案已预留挂载纯文本自定义词表 `wuxing_user.txt`（未创建时静默忽略，零副作用）。只需在 Rime 用户目录新建 `wuxing_user.txt`（请仅保留在本地，勿提交到公开仓库），按 `内容<Tab>编码<Tab>权重` 格式填写即可：

```text
me@example.com	oyx	100
13800138000	odh	100
北京市海淀区xxx	odz	100
```

> 推荐使用 `o` 开头编码（与 `orq/osj/oxq` 一致，不和正常双拼词冲突）；若想直接复用原版小鹤的 `flypy_user.txt`，在 `wuxing.custom.yaml` 的 `patch:` 下加一行 `custom_phrase/user_dict: flypy_user` 即可无缝迁移。

#### 2. 开启反查与挂载私有 Lua（`wuxing.custom.yaml`）

主方案保持零外部词库依赖；如需开启**大陆简体全拼反查**（忘记形码时按 `` ` `` 查五形编码）或挂载个人私有 Lua 脚本，按下面三步配置即可（升级五形主方案时不会被覆盖）：

1. 下载雾凇拼音的大陆规范简体单字表 [`8105.dict.yaml`](https://raw.githubusercontent.com/iDvel/rime-ice/main/cn_dicts/8105.dict.yaml)，放入 Rime 用户目录（不建议直接用 Rime 自带 `luna_pinyin`，其默认出繁体字，繁简异形字会匹配不到简体五形编码）。
2. 在 Rime 用户目录新建最小依赖方案 `8105.schema.yaml`（**无需**加入 `default.custom.yaml` 的 `schema_list`，仅用于触发 Rime 编译反查词库）：
   ```yaml
   schema:
     schema_id: "8105"
     name: "8105 简体拼音反查"
     version: "1.0"
   speller:
     alphabet: zyxwvutsrqponmlkjihgfedcba
   translator:
     dictionary: "8105"
     enable_user_dict: false
   ```
3. 在 Rime 用户目录新建 `wuxing.custom.yaml`：
   ```yaml
   patch:
     # 声明反查依赖方案，触发 Rime 自动编译 8105.dict.yaml
     schema/dependencies:
       - "8105"
     # 开启全拼反查（按反引号 ` 进入反查，如 `ji 查看简体字五形编码并上屏）
     # 如需五笔画反查（h横 s竖 p撇 n捺 z折），可将下方 8105 改为 stroke
     recognizer/patterns/reverse_lookup: "^`[a-z]*'?$"
     engine/translators/+:
       - reverse_lookup_translator
       # 如需追加个人私有 Lua 脚本（放进 lua/ 目录，不覆盖 rime.lua）：
       # - lua_translator@*my_custom_lua
     reverse_lookup:
       dictionary: "8105"
       enable_user_dict: false
       prefix: "`"
       suffix: "'"
       tips: "〔拼音反查〕"
   ```

保存后点击 **重新部署（Deploy）** 即可生效。

## 四、本地构建与维护

仓库仅依赖 Python 3 标准库，无需安装任何第三方包。首次构建会自动拉取基础底表至 `official/`（已加入 `.gitignore`）：

```bash
# 自动下载底表并构建词库、方案与审计报告（输出至 dist/）
make build

# 如国内访问 GitHub raw 较慢，可指定镜像前缀
make build MIRROR=https://ghfast.top/

# 运行格式与核心编码自检
make check

# 打包发布用压缩包（dist/release/wuxing-rime.zip & wuxing-tables.zip）
make release

# 清理构建产物（make distclean 会一并清理 official/ 底表缓存）
make clean
```

**日常维护流程**：直接编辑 `ext_dicts/rime_ice_ai_filtered.dict.yaml`（标准 `词语<Tab>拼音<Tab>词频` 格式）并 `git push`，GitHub Actions 会自动生成新的 Release 并附上最新的审计报告。

## 五、目录结构

```text
wuxing/
├── .github/workflows/release.yml        # GitHub Actions 自动构建与发版工作流
├── .gitignore                           # 忽略 dist/ 产物与 official/ 底表缓存
├── LICENSE                              # GNU GPL-3.0 开源协议
├── Makefile                             # 本地构建、底表拉取、校验与打包入口
├── config.json                          # 编码规则、剪枝阈值、底表地址与导出目标
├── ext_dicts/
│   ├── rime_ice_ai_filtered.dict.yaml   # 扩展源词库：基于雾凇基础词库经 AI 过滤提纯
│   └── ref_weights.tsv                  # 雾凇参考词频（用于 5 码槽位真实词频排序）
├── lua/
│   └── wuxing_date.lua                  # 日期/时间/星期 Lua 翻译器（orq/osj/oxq）
├── scripts/
│   └── build.py                         # 零依赖纯 5 码构建脚本（含自动拉取底表）
└── README.md
```

## 六、词库来源、免责声明与开源协议

- **扩展词库来源**：基于 [雾凇拼音 (rime-ice)](https://github.com/iDvel/rime-ice) 基础词库，在此基础上使用 AI 进行了多轮语料过滤与高频补漏提纯。
- **兼容说明与声明**：本方案兼容何海峰老师的 [小鹤音形](https://flypy.cc/) 编码规则，构建时由用户本地或 CI 环境自动拉取公开社区镜像中的基础底表，本仓库本身不分发小鹤官方原版词库文件。本项目为个人开源非商业第三方作品，与小鹤音形官方无任何隶属或授权关系。
- **讨论缘起**：[zerovip/bcsu#5](https://github.com/zerovip/bcsu/issues/5)。
- **开源协议**：本项目构建脚本与自维护扩展词库采用 [GNU General Public License v3.0 (GPL-3.0)](LICENSE) 协议开源（与上游雾凇词库保持一致）。
