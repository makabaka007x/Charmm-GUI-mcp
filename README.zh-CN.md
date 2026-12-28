# CHARMM-GUI Codex 插件

[English](README.md)

这是一个非官方 Codex 插件，可提交 CHARMM-GUI Quick Bilayer 作业、按作业 ID 查询进度，以及下载模拟输入归档。支持原生 Windows 和 WSL，能在建膜前后生成离线膜预览。

## 功能

- 构建纯脂双层，或使用已有的 CHARMM-GUI PDB Reader 作业 ID 构建含蛋白的双层膜。上下叶可分别指定脂质比例。
- 查询作业状态并下载结果。默认启用 Quick Bilayer 的 FF-Converter，生成适用于 GROMACS 等模拟引擎的输入文件。
- 提交前显示示意膜平面。下载后自动生成交互式 HTML 和 PNG，PNG 包含侧视图、上下叶俯视图及每叶脂质数。
- HTML 可离线打开，支持旋转、缩放、切换上下叶，以及查看单个头基的信息。

## 安装

需要 Codex CLI、Node.js 18+、Python 3.8+ 和 CHARMM-GUI 账号。使用原生 Windows 时打开 PowerShell。使用 WSL 时开启 Windows 互操作，并在 WSL 终端运行。安装和使用应在同一个 Codex 执行环境中进行。

从 [GitHub Releases](https://github.com/makabaka007x/charmm-gui-codex/releases/latest) 下载并解压安装包，或克隆本仓库。进入含 `install.cjs` 的目录后运行：

```text
node install.cjs
node charmm-gui/skills/charmm-gui/scripts/launch.cjs login
node charmm-gui/skills/charmm-gui/scripts/launch.cjs session
```

在终端中输入 CHARMM-GUI 邮箱和密码，密码输入时不会显示。用于自动续登的凭据在本机由 Windows DPAPI 保护。Windows 和 WSL 各自保存登录状态。`session` 成功时返回 `"authenticated": true`。在对应环境运行 `logout` 可清除保存的登录。

在 Codex 中打开新会话并选择 **CHARMM-GUI**。如果以前通过 `codex plugin marketplace add` 安装过旧版，先运行 `codex plugin marketplace remove charmm-gui-local` 移除旧的插件源，再安装新版。

WSL 的 PNG 导出使用 Pillow，安装器会尝试准备这个依赖。如果失败，确认当前 Python 有 `pip`，再运行 `node charmm-gui/skills/charmm-gui/scripts/launch.cjs setup-preview`。原生 Windows 使用 Windows PowerShell 和系统绘图功能导出 PNG。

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

示意图用网格点表示膜平面。实际膜图中每个点代表一个脂质，用磷脂的 P 原子或甾醇的 O3 原子定位。上下叶计数与拓扑交叉核对，归档含建膜阶段的每叶计数时也会一并核对。当前支持位于正交盒中央、膜法向沿 Z 轴的平面双层。原始归档和 GROMACS 文件保持原样。

含蛋白体系先在 CHARMM-GUI 网页上准备结构，再提供 PDB Reader 的作业 ID。若涉及支持的翻译后修饰，也在该步骤提前准备。

[CHARMM-GUI API 总览](https://www.charmm-gui.org/?doc=api&module=general) · [Quick Bilayer API](https://charmm-gui.org/?doc=api&module=quickb)
