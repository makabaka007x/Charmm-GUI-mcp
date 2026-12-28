---
name: charmm-gui
description: Use CHARMM-GUI from local Codex on native Windows or WSL to build Quick Bilayer systems, check job status, and download simulation inputs. Help set up terminal login and route protein and PTM preparation.
---

Use the bundled CHARMM-GUI MCP tools for authenticated operations. Node.js
starts the native Python interpreter on the active host. If direct tools are
unavailable, use the equivalent `status`, `bilayer`, or `download` commands
through [the launcher](scripts/launch.cjs) from this skill's installed directory.
Run `node <launcher> <command> --help` for the command arguments.

For first use, have the user run `node <launcher> login` in PowerShell for
native Windows or in their WSL terminal for WSL. Credentials are entered at
the terminal prompt. The client caches a
short-lived API token and uses Windows DPAPI to protect the credentials it
needs for automatic reauthentication. Windows and WSL have their own local
login storage. If login is rejected or the Windows user changes, ask the
user to run login again. `logout` removes both files for the active host.
Never ask for passwords or bearer tokens in chat, through MCP, or through
command arguments. Do not read or print the credential files.

## Quick Bilayer

- Use `session_status` to verify the session without submitting a job.
- For a pure bilayer, explicitly set `membrane_only`. For a protein, use its
  existing PDB Reader job ID from the same account. Use `clone_job` to retain
  the input job for later builds.
- Use a named membrane preset, or specify both leaflet compositions in
  CHARMM-GUI lipid notation, for example `POPC:CHL1=3:2`. Confirm missing
  scientific choices when they affect the requested setup.
- Record the returned job ID. Check job status by ID. If submission times out
  or its outcome is uncertain, check the user's job list on the CHARMM-GUI
  website before considering a second submission.
- Check status before downloading. Provide an existing absolute output
  directory in the active host's path format. The download tool saves the
  archive without overwriting an existing file.
- For an upstream PTM, use the web PDB Reader for supported modifications, or
  prepare and verify the modified residue and compatible force-field topology
  separately. Pass the resulting PDB Reader job ID to Quick Bilayer when
  appropriate. There is no documented PTM or PDB Reader submission API in
  this integration. Do not infer a patch from a renamed residue.

[Official API overview](https://www.charmm-gui.org/?doc=api&module=general)
and [Quick Bilayer parameters](https://charmm-gui.org/?doc=api&module=quickb).

## Offline HTML and PNG preview

When the user asks for a membrane preview with a build, call
`prepare_membrane_preview` before making the submission. Present the PNG
inline where supported, and provide the offline HTML link. Its guide points
are schematic.
When the requested job finishes, call `download_job` with the recipe's
explicit `lipid_names` and the output directory. It automatically generates
the final HTML and PNG beside the archive and returns the counts and preview
paths. Present the final image and link the files. If a preview reports an
error, keep the successful download and report which preview was unavailable.
For an existing archive, call `prepare_membrane_result` directly. There is
no need to submit or download the job again.

If PNG support is missing in WSL, the user can run `node <launcher> setup-preview`
once to install Pillow into the plugin's local dependency folder. Keep the
HTML available in the meantime.
