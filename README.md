# 五形（wuxing）

**给小鹤音形用户的 25 万+ 大词库 5 码方案**（`4 码音 + 第 5 码首字首形`），100% 兼容小鹤音形编码规则，非官方开源项目。

> **为什么做「五形」？**
>
> 用过小鹤音形的人大概率都遇到过这个打断：脑子里想到一个很常用的词，顺手敲完 4 码却发现词库里没有，只好把刚打的 4 个字母全删掉，再退回单字一个个重打。
>
> 五形想解决的就是这件事——**只要你直觉认为它是个常用词，绝大多数情况下都能在最多 5 码内直接打出来**。4 码没出现时无需删码回退，顺手补敲**首字首形（第 5 码）**即可直出。

---

## 一、一眼看懂：第 5 码怎么打？

第 5 码就是**第一个字的首形**（和小鹤音形单字的第 3 码完全一致，零额外记忆成本）。4 码没出现时无需删码，顺手补敲 1 码直接出词：

| 场景 | 想打的词 | 原版小鹤 4 码 | 五形 5 码（补首字首形） | 打字体验 |
| :--- | :--- | :--- | :--- | :--- |
| **日常高频** | **个人** | `gerf` → `各人` | `gerfr`（个 = 人 `r`） | 唯一候选，**自动上屏** |
| **日常高频** | **简历** | `jmli` → `建立` | `jmliv`（简 = 竹 `v`） | 唯一候选，**自动上屏** |
| **职场常用** | **解决方案** | `jjfa` → `激将法` | `jjfad`（解 = 刀 `d`） | 唯一候选，**自动上屏** |
| **日常高频** | **一半** | `yibj` → `一般` | `yibja`（一 = 横 `a`） | 首选直出，无需回删 |
| **知名人名** | **李白** | `libd` → `礼拜` | `libdm`（李 = 木 `m`） | 唯一候选，**自动上屏** |
| **知名人名** | **金庸** | `jbys` → `禁用` | `jbysr`（金 = 人 `r`） | 唯一候选，**自动上屏** |
| **经典歇后语** | **竹篮打水一场空** | `vldk` → `装订` | `vldkp`（竹 = 撇 `p`） | 7 字歇后语 5 码**自动上屏** |
| **2 码兜底** | **按键** | `anjm` → `案件`（原 `aj` 保留） | `anjmf`（按 = 扌 `f`） | 忘掉 2 码也能 5 码**自动上屏** |

> 同理，像 **搬起石头砸自己的脚（`bqujf`）**、**鲁迅（`luxya`）**、**关羽（`gryub`）**、**中国人（`vgrfl`）**、**研究生（`yjugu`）**、**洞房（`dsfhd`）** 这类原版小鹤没有的高频词，在五形里全部都能 5 码唯一直出、自动上屏。

---

## 二、核心亮点

- **词库够大（25.4 万多字词，原版小鹤近 5 倍）**：收录日常高频词、专业术语、常见机构/专名及常用 5 字以上长词（总词条 **271,716 条**），大幅减少「4 码打空回删重打单字」的挫败感。
- **老用户零迁移成本（1~4 码 100% 兼容小鹤）**：原版 1~3 码简码、4 码单字与 52,902 条原版 4 码词及顺位原封不动，**绝不新增任何 4 码重码**；同时为 76 个缺全码的官方 2 码高频词（如 `按键 / 一直 / 知道 / 小时 / 联系`）额外补充了 5 码兜底。
- **盲打手感依然干净**：**超过 95% 的 5 码词是唯一候选**，敲完第 5 码自动上屏无需按空格；全库词频加权选重率仅 **2.30%**，极少数重码用 `;`（二选）和 `'`（三选）盲选，彻底杜绝深层翻页噪音。
- **开箱即用，全平台 Rime 通用**：一套方案文件通吃 **macOS / Windows / Linux / Android**，内置日期时间快捷输入（`orq / osj / oxq`）且不覆盖你原有的 `rime.lua`；同时提供纯文本码表供百度等第三方输入法使用。

---

## 三、3 步快速安装

前往本仓库右侧 **[Releases](https://github.com/zzhirong/wuxing/releases)** 页面，下载最新版 **`wuxing-rime.zip`**（百度输入法等非 Rime 用户下载同页面的 `wuxing-tables.zip`）。

### 桌面端（macOS / Windows / Linux）

1. **解压复制**：解压 `wuxing-rime.zip`，将里面的 `wuxing.schema.yaml`、`wuxing.dict.yaml` 和 `lua/wuxing_date.lua` 复制到 Rime 用户配置目录：
   - **macOS（鼠须管 Squirrel）**：`~/Library/Rime/`
   - **Windows（小狼毫 Weasel）**：`%APPDATA%\Rime\`
   - **Linux（fcitx5-rime）**：`~/.local/share/fcitx5/rime/`
2. **启用方案**：在用户目录的 `default.custom.yaml` 中加入 `wuxing`（如果已有其他方案，请在原有列表下追加一行，不要覆盖）：
   ```yaml
   patch:
     schema_list:
       - schema: wuxing
   ```
3. **重新部署**：点击输入法菜单中的 **「重新部署（Deploy）」**，切换至 **「五形」** 即可使用。

### 手机端（Android 同文输入法 Trime）

1. 解压 `wuxing-rime.zip`，将所有文件复制到手机的 `/sdcard/rime/` 目录。
2. 确保 `/sdcard/rime/` 下存在基础配置文件 `default.yaml`（并在 `schema_list` 中包含 `wuxing`，或通过 `default.custom.yaml` 追加）。
3. 打开 Trime 点击 **「部署」**，在方案列表中选择 **「五形」**。

---

## 四、按键速查

| 按键 / 编码 | 功能说明 |
| :--- | :--- |
| **5 码唯一候选** | 自动上屏，无需按空格 |
| **`空格`** | 上屏第 1 选（4 码词需按空格上屏） |
| **`;`（分号）** | 有候选时选第 2 选；无候选时正常输入中文分号 `；` |
| **`'`（单引号）** | 选第 3 选（极少数高频 3 重词） |
| **`Tab`** | 清空当前未上屏的编码 |
| **`orq` / `osj` / `oxq`** | 快速输入当前日期 / 时间 / 星期 |

> [!NOTE]
> **给原版小鹤老用户的一个小提醒**：因为本方案支持 5 码出词，**4 码词需要按空格上屏**；原版小鹤「打完 4 码直接敲下一字顶屏」的习惯在 5 码空码时会触发清屏。通常上手 1~2 天即可自然适应。

---

## 五、进阶玩法（按需展开）

<details>
<summary><strong>1. 自定义个人短语（邮箱、手机号、常用地址等）</strong></summary>

方案已默认预留 `wuxing_user.txt` 挂载位（文件不存在时静默忽略，零影响）。只需在 Rime 用户目录新建纯文本文件 `wuxing_user.txt`（仅放本地，勿公开上传），按 `内容<Tab>编码<Tab>权重` 格式填写即可：

```text
me@example.com	oyx	100
13800138000	odh	100
北京市海淀区xxx	odz	100
```

> 推荐使用 `o` 开头编码（与 `orq/osj/oxq` 一致，不和正常双拼词冲突）；若想直接复用原版小鹤的 `flypy_user.txt`，在 `wuxing.custom.yaml` 的 `patch:` 下加一行 `custom_phrase/user_dict: flypy_user` 即可无缝迁移。

</details>

<details>
<summary><strong>2. 开启简体拼音反查（忘记形码时按 <code>`</code> 查编码）与挂载私有 Lua</strong></summary>

主方案保持零外部词库依赖；如需开启**大陆规范简体全拼反查**或挂载自己的私有 Lua 脚本，按下面三步配置（以后升级五形主方案时不会被覆盖）：

1. 下载雾凇拼音的简体单字表 [`8105.dict.yaml`](https://raw.githubusercontent.com/iDvel/rime-ice/main/cn_dicts/8105.dict.yaml) 放入 Rime 用户目录（不建议直接用 Rime 自带 `luna_pinyin`，其默认出繁体，繁简异形字会查不到简体编码）。
2. 在 Rime 用户目录新建最小依赖方案 `8105.schema.yaml`（**无需**加入 `default.custom.yaml` 的 `schema_list`，仅用于触发编译反查词库）：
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
     schema/dependencies:
       - "8105"
     # 按反引号 ` 进入全拼反查，例如输入 `ji 查看简体字的五形编码并上屏
     # 如需五笔画反查（h横 s竖 p撇 n捺 z折），可将 8105 改为 stroke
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

</details>

---

## 六、开发与定制

如果你想查看完整的重码/码长审计指标、从源码自行构建词库，或基于仓库内已持久化的 **10.8 万条 `qwen4-max` AI 分桶资产** 离线定制属于自己的词库，请移步：

👉 **[开发、构建与词库维护指南（docs/DEVELOPMENT.md）](docs/DEVELOPMENT.md)**

---

## 七、致谢、免责声明与开源协议

- **扩展词库来源**：基于 [雾凇拼音 (rime-ice)](https://github.com/iDvel/rime-ice) 基础词库，结合多轮 AI 精校过滤与 5 码纯空槽细粒度捞回构建。
- **兼容说明与免责声明**：本方案兼容何海峰老师的 [小鹤音形](https://flypy.cc/) 编码规则，构建时由用户本地或 CI 环境自动拉取公开社区镜像中的基础底表，本仓库本身不分发小鹤官方原版词库文件。本项目为个人开源非商业第三方作品，与小鹤音形官方无任何隶属或授权关系。
- **讨论缘起**：[zerovip/bcsu#5](https://github.com/zerovip/bcsu/issues/5)。
- **开源协议**：本项目构建脚本、自维护扩展词库与 AI 标记资产采用 [GNU General Public License v3.0 (GPL-3.0)](LICENSE) 协议开源（与上游雾凇词库保持一致）。
