# appstore

一个用于 **发布和运营 iOS App Store 应用** 的 Agent Skill：审核红线与拒审案例库、用 [`asc`](https://asccli.sh) CLI 驱动 App Store Connect、脚本化生成多语言截图、以及跨区商店的 ASO 关键词方法论。

适用于 Claude Code 及所有兼容 `SKILL.md` 格式的 Agent 平台。

*[English](README.md)*

## 这个 skill 解决什么

App Store 发版最贵的成本不是操作，是**一次审核往返 24–48 小时**。所以它的全部设计目标是：把所有能在本地跑的检查，都在提交前跑掉。

三条流水线，三个不同的真相来源 —— 混淆它们是损失的来源：

| 流水线 | 真相在哪 | 典型翻车 |
|---|---|---|
| 二进制 + 版本号 | ASC **版本记录** | 从 `asc builds list` 猜下一个版本号 → 版本号永久虚高 |
| 商店文案 | 仓库里的 `source/<locale>.md` | 直接在 ASC 网页改而不写回 → 下次生成静默回滚线上修复 |
| 截图 | **截图脚本**，不是 PNG 文件 | 手工截图无法为下个版本复现 |

## 内容

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 主入口：三条流水线、四条铁律、发版主干、审核红线 |
| `references/metadata.md` | 多语言文案作为数据流水线：源格式、生成、lint 门禁、drift 陷阱、字符预算 |
| `references/screenshots.md` | 脚本化模拟器截图：造数据、启动参数、合成、上传、校验 |
| `references/aso.md` | 关键词：免费数据源、跨语言索引映射、死词、可证伪实验设计 |
| `references/review.md` | 拒审案例库、提交前 checklist、Review Notes 怎么写 |
| `scripts/` | 5 个脚本，见下 |

## 前置条件

- **[`asc`](https://asccli.sh) ≥ 2.0.0** — `brew install asc`（MIT 协议，第三方开源 CLI，非 Apple 官方）
- **Python ≥ 3.10** — 脚本用了 `X | Y` 类型标注
- **Xcode 命令行工具** — 仅截图与本地构建步骤需要
- 一个 **App Store Connect API team key**，角色为 App Manager 或 Admin

> ⚠️ **In-App Purchase key 不能用于 Connect API**。它会让 `asc doctor` 全绿、JWT 也能正常签发，但 `asc apps list` 会被 Apple 以 `credentials invalid` 拒绝。

## 安装

下载 ZIP 或 clone 后，把整个目录放进 Agent 的 skills 目录：

```
# Claude Code
~/.claude/skills/appstore/

# 或项目级
<your-project>/.claude/skills/appstore/
```

Agent 会根据 `SKILL.md` 的 frontmatter 自动判断何时加载。

### 与 `asc` 自带 skill pack 的关系

`asc` 本身提供 `asc install-skills`（安装 Rork 官方 skill pack）、`asc init`、`asc docs`。本 skill 与之**互补且独立**：官方 pack 是命令参考，本 skill 是操作判断（哪条流水线拥有什么、什么会被拒、什么必须校验）。两者同时安装不冲突；**flag 语法一律以 `asc <cmd> -h` 为准**。

## 脚本

复制整个 `scripts/` 目录到项目里，改 `gen-metadata.py` 顶部的常量。

| 脚本 | 作用 |
|---|---|
| `source_format.py` | `source/<locale>.md` 的共享解析器；生成器和 linter 都 import 它，保证两者永不分歧 |
| `gen-metadata.py` | `source/*.md` → `asc metadata push` 读取的 canonical JSON 树 |
| `aso-lint.py` | 门禁：结构、双计数模式字符上限、关键词格式、商标。exit 1 阻断发版 |
| `verify-shots.py` | 用 ASC 的 `sourceFileChecksum` 对比本地暂存文件，逐 locale 逐文件 |
| `rank-check.py` | iTunes Search API 排名探针，按 (国家 × 词)，每天一个 CSV，看差值 |

典型顺序：

```sh
python3 scripts/aso-lint.py --source source --strict
python3 scripts/gen-metadata.py --version 1.2.2
asc metadata validate --dir metadata
asc metadata push --app "$APP" --app-info "$APP_INFO_ID" --version 1.2.2 --dir metadata --dry-run
```

源文件格式（每个 locale 一个文件，六个固定标题，值放在代码围栏里）：

````markdown
# en-US

## Name (30)
```
Rally Coach
```

## Subtitle (30)
```
Track every match
```

## Promotional Text (170)
```
...
```

## Keywords (100)
```
badminton,tennis,rally
```

## Description (4000)
```
...
```

## What's New (4000)
```
...
```
````

标题里的字符数只是给人看的注释，解析器忽略它并从值本身重新计算。

## 安全须知

- **`asc metadata push` 不带 `--dry-run` 会直接写生产**（`--confirm` 仅在 `--allow-deletes` 或 `--review-dir` 时才必需）
- **永远不要用 `--allow-deletes`** —— 它会把每一个本地没有、远端存在的 locale 规划为删除
- `.p8` 权限设为 600，且 `.p8` / `.env` 必须 git-ignore（本仓库 `.gitignore` 已包含）
- 提交审核是对外动作，跑 `asc publish appstore --submit` 前先跟人确认

## 验证状态

**2026-08 对 asc 2.0.0 与 3.5.0 双版本验证** —— 两者的 flag 表面和 canonical metadata schema 完全一致。每个 reference 文件末尾都有各自的验证声明。

需要注意的时效性差异：

- **`asc` 的 flag** —— 会随版本变动。`asc <cmd> -h` 是唯一权威。
- **Apple 的字符上限和审核规则** —— 变动较少，但解释权在 Apple。
- **ASO 索引映射与 hints 端点** —— 未公开、无版本、逆向得来。`references/aso.md` 里的单字段探针就是为了让你自己复验而存在的。

案例库里的拒审记录来自真实上架应用的实际经历，是高价值先验，不是对审核指南的穷举解读。

## 测试

```sh
python3 -m pytest tests/ -q
```

## 免责声明

本项目与 Apple Inc. 无任何关联。App Store、App Store Connect、iPhone、TestFlight 等为 Apple Inc. 的商标。`asc` 是 Rork 开发的第三方 CLI，非本项目所有。

`references/screenshots.md` 中提到从 Apple 设计资源下载设备外框（bezel）—— 那些素材受 Apple 自身的授权条款约束，本仓库不包含也不分发它们。

## License

[MIT](LICENSE)
