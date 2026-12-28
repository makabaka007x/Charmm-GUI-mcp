# CHARMM-GUI for Codex

[简体中文](README.zh-CN.md)

An unofficial Codex plugin for submitting CHARMM-GUI Quick Bilayer jobs, checking their status, and downloading simulation input archives. It runs in native Windows or WSL and can generate offline membrane previews before and after a build.

## Features

- Build pure lipid bilayers or reuse a CHARMM-GUI PDB Reader job ID to build a protein-containing bilayer. Specify lipid ratios independently for each leaflet.
- Check job status by ID and download the completed archive. Quick Bilayer's FF-Converter is enabled by default to generate inputs for engines including GROMACS.
- Preview schematic leaflet planes before submission. After download, generate an interactive HTML view and a PNG with the side view, two top views, and lipid counts by leaflet.
- View the HTML offline. Rotate or zoom, toggle the upper and lower leaflets, and inspect individual headgroup markers.

## Install

Requirements: Codex CLI, Node.js 18+, Python 3.8+, and a CHARMM-GUI account. Use PowerShell for native Windows, or a WSL terminal with Windows interop enabled. Run the commands in the same environment where you use Codex.

Download and extract the ZIP installer from [GitHub Releases](https://github.com/makabaka007x/charmm-gui-codex/releases/latest), or clone this repository. From the folder containing `install.cjs`, run:

```text
node install.cjs
node charmm-gui/skills/charmm-gui/scripts/launch.cjs login
node charmm-gui/skills/charmm-gui/scripts/launch.cjs session
```

Enter your CHARMM-GUI email and password at the terminal prompt. The password is hidden while you type. Windows DPAPI protects the local credentials used to renew the API session. Windows and WSL store login state separately. `session` should return `"authenticated": true`. Use `logout` in the same terminal to remove that environment's saved login.

Open a new Codex conversation and select **CHARMM-GUI**. If you installed an older build using `codex plugin marketplace add`, remove the old source with `codex plugin marketplace remove charmm-gui-local` before running the new installer.

On WSL, PNG export uses Pillow. The installer attempts to set it up. If setup needs to be retried, make sure Python's `pip` is available, then run `node charmm-gui/skills/charmm-gui/scripts/launch.cjs setup-preview`. Native Windows uses Windows PowerShell and system drawing for PNG export.

## Example workflows

**Build and preview a membrane**

> Show me the schematic first, then build a small pure POPC bilayer. When the job finishes, download the GROMACS inputs and generate HTML and PNG previews with leaflet counts.

**Generate previews from an existing archive**

Pass an absolute path to the downloaded archive and an existing absolute output directory. Replace `POPC` with the lipid names from the original recipe when analyzing a different system.

```powershell
node charmm-gui/skills/charmm-gui/scripts/launch.cjs membrane-result "D:\MD\charmm-gui-job.tgz" "D:\MD\previews" POPC
```

```bash
node charmm-gui/skills/charmm-gui/scripts/launch.cjs membrane-result \
  "/mnt/d/MD/charmm-gui-job.tgz" "/mnt/d/MD/previews" POPC
```

The schematic uses guide points. An assembled preview uses one marker per lipid, at the phospholipid phosphorus or sterol O3 atom. Upper and lower leaflet totals are checked against the topology and, when available, the builder's leaflet totals. This analysis supports planar bilayers centered in an orthorhombic box with the membrane normal along Z. The simulation archive and GROMACS files are kept intact.

For protein-containing systems, prepare the structure on the CHARMM-GUI website and supply its PDB Reader job ID. Prepare supported post-translational modifications in that upstream step.

[CHARMM-GUI API overview](https://www.charmm-gui.org/?doc=api&module=general) · [Quick Bilayer API](https://charmm-gui.org/?doc=api&module=quickb)
