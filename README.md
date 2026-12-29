# Charmm-GUI-mcp

[简体中文](README.zh-CN.md)

CHARMM-GUI is a web-based graphical interface built around CHARMM (Chemistry at Harvard Macromolecular Mechanics). It simplifies the preparation of molecular systems and input files for molecular dynamics simulations. [CHARMM-GUI](https://www.charmm-gui.org/)

This unofficial local MCP server connects agents to the CHARMM-GUI Quick Bilayer API on native Windows and WSL. Use it with Codex, Claude Code, Cursor, GitHub Copilot, or another client that supports local MCP over standard input and output (stdio).

## Features

- Build pure lipid bilayers or reuse a CHARMM-GUI PDB Reader job ID to build a protein-containing bilayer. Specify lipid ratios independently for each leaflet.
- Check job status by ID and download the completed archive. Quick Bilayer's FF-Converter is enabled by default to generate inputs for engines including GROMACS.
- Preview schematic leaflet planes before submission. After download, generate an interactive HTML view and a PNG with the side view, two top views, and lipid counts by leaflet.
- View the HTML offline. Rotate or zoom, toggle the upper and lower leaflets, and inspect individual headgroup markers.

## Example: POPC bilayer preview

![Side view and separate top views of a POPC bilayer with 23 lipids in each leaflet](docs/images/popc-bilayer-preview.png)

This PNG was generated from a completed CHARMM-GUI Quick Bilayer build. The upper leaflet (teal) and lower leaflet (orange) each contain **23 POPC molecules**, for a total of **46**. Each dot marks one lipid headgroup.

## Set up and sign in

Install Node.js 18+ and Python 3.8+ and have a CHARMM-GUI account ready. Use PowerShell on native Windows or a WSL terminal with Windows interop enabled. Run setup in the environment where your agent will execute.

Clone this repository or extract the Windows and WSL package from [GitHub Releases](https://github.com/makabaka007x/Charmm-GUI-mcp/releases/latest). From the repository or extracted package root, run:

```text
node charmm-gui/skills/charmm-gui/scripts/launch.cjs login
node charmm-gui/skills/charmm-gui/scripts/launch.cjs session
```

Enter credentials at the terminal prompt. Windows DPAPI protects the local credentials used to renew the API session. Agents running under the same user in the same environment share the saved login. Windows and WSL store their sessions separately. The check returns `"authenticated": true` on success. Run the launcher with `logout` to clear that environment's login.

On WSL, run the launcher with `setup-preview` if you need to install Pillow for PNG export. This command uses Python's `pip`. Native Windows uses Windows PowerShell and system drawing for PNG export.

## Connect your agent

**Codex plugin.** Run `node install.cjs` with the Codex CLI on your PATH. Then open a new Codex conversation and select **CHARMM-GUI**. The installer also prepares PNG dependencies. If an older installation registered a marketplace via `codex plugin marketplace add`, remove that old source with `codex plugin marketplace remove charmm-gui-local` before installing.

**Claude Code, Cursor, or another stdio MCP client.** Generate JSON with the absolute launcher path for your operating environment:

```text
node charmm-gui/skills/charmm-gui/scripts/launch.cjs config
```

| Client | Where to add the generated entry |
| --- | --- |
| Claude Code | Merge the entry into your project's root `.mcp.json` under `mcpServers`. Approve the server when prompted and check it with `/mcp`. [Claude Code MCP docs](https://code.claude.com/docs/en/mcp) |
| Cursor | Merge it into the project's `.cursor/mcp.json` or the user-level `.cursor/mcp.json` in your home directory. [Cursor MCP guide](https://cursor.com/guides/coding-agent-mcp) |
| Other local MCP clients | Use command `node` with two arguments, the generated absolute launcher path and `serve`. Use the client's stdio configuration format. |

**GitHub Copilot (VS Code or CLI).** Run the config command with `config copilot` to include its tools list. Merge the entry into Copilot Global (`$COPILOT_HOME/mcp-config.json` or `~/.copilot/mcp-config.json`) or the workspace root `.mcp.json` where supported. For older editor-managed VS Code configurations that use `.vscode/mcp.json`, use `config vscode` for the top-level `servers` format. [VS Code MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) · [Copilot CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)

Keep existing server entries when merging. Generate the configuration in Windows or WSL to match the agent's runtime. To check a connection, ask your agent to call `session_status`. The MCP server also provides `submit_bilayer`, `job_status`, `download_job`, `prepare_membrane_preview`, and `prepare_membrane_result`.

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

The schematic uses guide points. An assembled preview uses one marker per lipid, at the phospholipid phosphorus or sterol O3 atom. Lipid totals are checked against the topology. Leaflet totals are also compared with the builder's counts when available. This analysis supports planar bilayers centered in an orthorhombic box with the membrane normal along Z. The simulation archive and GROMACS files are kept intact.

For protein-containing systems, prepare the structure on the CHARMM-GUI website and supply its PDB Reader job ID. Prepare supported post-translational modifications in that upstream step.

[CHARMM-GUI API overview](https://www.charmm-gui.org/?doc=api&module=general) · [Quick Bilayer API](https://charmm-gui.org/?doc=api&module=quickb)
