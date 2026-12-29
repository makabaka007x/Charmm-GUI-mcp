# Charmm-GUI-mcp

[English](README.md)

CHARMM-GUI 是基于 CHARMM（Chemistry at Harvard Macromolecular Mechanics，哈佛大分子力学化学）的网页图形用户界面，用于简化分子动力学模拟体系和输入文件的准备。 [CHARMM-GUI 官网](https://www.charmm-gui.org/)

本项目是一个非官方的本地 MCP 服务，通过 CHARMM-GUI Quick Bilayer API 建膜、查进度和下载结果。支持原生 Windows 和 WSL，可接入 Codex、Claude Code、Cursor、GitHub Copilot 及其他支持本地 stdio MCP 的 Agent。

## 功能

- 构建纯脂双层，或使用已有的 CHARMM-GUI PDB Reader 作业 ID 构建含蛋白的双层膜。上下叶可分别指定脂质比例。
- 查询作业状态并下载结果。默认启用 Quick Bilayer 的 FF-Converter，生成适用于 GROMACS 等模拟引擎的输入文件。
- 提交前显示示意膜平面。下载后自动生成交互式 HTML 和 PNG，PNG 包含侧视图、上下叶俯视图及每叶脂质数。
- HTML 可离线打开，支持旋转、缩放、切换上下叶，以及查看单个头基的信息。

## 示例：POPC 双层膜预览

![POPC 双层膜侧视图及上下叶俯视图，上下叶各含 23 个脂质](docs/images/popc-bilayer-preview.png)

这张 PNG 来自一次已完成的 CHARMM-GUI Quick Bilayer 建膜作业。青色上叶和橙色下叶各有 **23 个 POPC**，共 **46 个**。每个点代表一个脂质头基。

## 准备环境和登录

需要 Node.js 18+、Python 3.8+ 和 CHARMM-GUI 账号。原生 Windows 使用 PowerShell，WSL 需要开启 Windows 互操作。请在 Agent 实际运行的环境里配置。

克隆本仓库，或从 [GitHub Releases](https://github.com/makabaka007x/Charmm-GUI-mcp/releases/latest) 下载并解压 Windows 和 WSL 安装包。在仓库根目录或解压后的目录运行：

```text
node charmm-gui/skills/charmm-gui/scripts/launch.cjs login
node charmm-gui/skills/charmm-gui/scripts/launch.cjs session
```

在终端输入账号凭据。用于续登的本地凭据由 Windows DPAPI 保护。同一用户在同一运行环境下，可在多个 Agent 之间复用登录。Windows 和 WSL 各自保存登录状态。`session` 返回 `"authenticated": true` 表示验证通过。用同一个启动器运行 `logout` 可清除当前环境的登录。

WSL 的 PNG 导出需要 Pillow。如需安装，确认 Python 中有 `pip`，再用启动器运行 `setup-preview`。原生 Windows 通过 Windows PowerShell 调用系统绘图功能导出 PNG。

## 接入不同 Agent

**Codex 插件。** 确认终端能运行 Codex CLI，然后运行 `node install.cjs`。在 Codex 新会话中选择 **CHARMM-GUI**。安装器也会尝试准备 PNG 依赖。如果曾通过 `codex plugin marketplace add` 注册过旧插件源，先运行 `codex plugin marketplace remove charmm-gui-local` 再安装。

**Claude Code、Cursor 或其他 stdio MCP 客户端。** 生成包含本机绝对路径的 JSON 配置：

```text
node charmm-gui/skills/charmm-gui/scripts/launch.cjs config
```

| 客户端 | 配置位置 |
| --- | --- |
| Claude Code | 将生成的条目合并到项目根目录 `.mcp.json` 的 `mcpServers` 对象。按提示授权后，用 `/mcp` 查看连接。 [Claude Code 文档](https://code.claude.com/docs/en/mcp) |
| Cursor | 合并到项目的 `.cursor/mcp.json`，或用户主目录下的 `.cursor/mcp.json`。 [Cursor 文档](https://cursor.com/guides/coding-agent-mcp) |
| 其他本地 MCP 客户端 | 使用客户端的 stdio 配置格式。命令是 `node`，两个参数依次为生成的启动器绝对路径和 `serve`。 |

**GitHub Copilot（VS Code 或 CLI）。** 用 `config copilot` 生成包含工具列表的配置，合并到 Copilot Global（`$COPILOT_HOME/mcp-config.json` 或 `~/.copilot/mcp-config.json`），也可在支持时使用工作区根目录的 `.mcp.json`。旧版 VS Code 若通过 `.vscode/mcp.json` 管理 MCP，用 `config vscode` 生成以 `servers` 为顶层键的配置。 [VS Code MCP 配置文档](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) · [Copilot CLI 文档](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)

合并配置时保留已有的服务条目。在与 Agent 一致的 Windows 或 WSL 环境中生成路径。连接后，可让 Agent 调用 `session_status` 检查登录。还可调用 `submit_bilayer`、`job_status`、`download_job`、`prepare_membrane_preview` 和 `prepare_membrane_result`。

## 使用示例

**从建膜到预览**

> 先显示示意膜平面，再建一个小的纯 POPC 双层膜。作业完成后下载 GROMACS 输入，生成标注上下叶脂质数的 HTML 和 PNG。

**从已有归档生成预览**

传入归档的绝对路径和已存在的输出目录。分析其他体系时，把 `POPC` 替换为原始配方中的脂质名称。

```powershell
node charmm-gui/skills/charmm-gui/scripts/launch.cjs membrane-result "D:\MD\charmm-gui-job.tgz" "D:\MD\previews" POPC
```

```bash
node charmm-gui/skills/charmm-gui/scripts/launch.cjs membrane-result \
  "/mnt/d/MD/charmm-gui-job.tgz" "/mnt/d/MD/previews" POPC
```

示意图用网格点表示膜平面。实际膜图中每个点代表一个脂质，用磷脂的 P 原子或甾醇的 O3 原子定位。脂质总数与拓扑交叉核对。归档包含建膜阶段的每叶计数时，也会分别核对上下叶。当前支持位于正交盒中央、膜法向沿 Z 轴的平面双层。原始归档和 GROMACS 文件保持原样。

含蛋白体系先在 CHARMM-GUI 网页上准备结构，再提供 PDB Reader 的作业 ID。若涉及支持的翻译后修饰，也在该步骤提前准备。

[CHARMM-GUI API 总览](https://www.charmm-gui.org/?doc=api&module=general) · [Quick Bilayer API](https://charmm-gui.org/?doc=api&module=quickb)
