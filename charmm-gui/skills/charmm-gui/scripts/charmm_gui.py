"""Local CHARMM-GUI client and stdio MCP entry point for Windows and WSL."""

import argparse
import base64
import getpass
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import membrane_view
import offline_preview

API = "https://charmm-gui.org/api"
WINDOWS = os.name == "nt"
if WINDOWS:
    local_app_data = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    STATE = local_app_data / "charmm-gui-codex"
    system_root = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    POWERSHELL = system_root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
else:
    STATE = Path.home() / ".local" / "state" / "charmm-gui-codex"
    POWERSHELL = Path("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")


class ClientError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirect())


def request(endpoint, *, token=None, query=None, data=None, form=None):
    headers = {}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        body = urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    url = f"{API}/{endpoint}"
    if query:
        url += "?" + urlencode(query)
    return OPENER.open(Request(url, data=body, headers=headers), timeout=45)


def json_response(response):
    try:
        payload = json.loads(response.read(2 * 1024 * 1024))
    except (UnicodeError, ValueError):
        raise ClientError("CHARMM-GUI did not return valid JSON.") from None
    if not isinstance(payload, dict):
        raise ClientError("CHARMM-GUI returned an unexpected JSON response.")
    if payload.get("error"):
        raise ClientError("CHARMM-GUI reported an error. Check the job or account on the website.")
    return payload


def dpapi(data, *, decrypt=False):
    executable = POWERSHELL if POWERSHELL.is_file() else shutil.which("powershell.exe")
    if executable is None:
        raise ClientError("Windows PowerShell is required for saved login.")
    operation = "Unprotect" if decrypt else "Protect"
    script = (
        "$ErrorActionPreference = 'Stop'; "
        "Add-Type -AssemblyName System.Security; "
        "$inputBytes = [Convert]::FromBase64String([Console]::In.ReadToEnd()); "
        f"$outputBytes = [Security.Cryptography.ProtectedData]::{operation}("
        "$inputBytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser); "
        "[Console]::Write([Convert]::ToBase64String($outputBytes))"
    )
    try:
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            input=base64.b64encode(data), capture_output=True, check=True, timeout=20,
        )
        return base64.b64decode(result.stdout.strip(), validate=True)
    except (OSError, subprocess.SubprocessError, ValueError):
        details = "Use your Windows account." if WINDOWS else "Run from WSL with Windows interop enabled."
        raise ClientError(f"Windows credential protection is unavailable. {details}") from None


def save_private(name, data):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=STATE, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            temporary.replace(STATE / name)
        finally:
            temporary.unlink(missing_ok=True)


def new_token(credentials):
    try:
        with request("login", data=credentials) as response:
            token = json_response(response).get("token")
    except HTTPError as exc:
        exc.close()
        if exc.code in (400, 401, 403):
            raise ClientError("CHARMM-GUI rejected the login. Run login in your terminal.") from None
        raise
    if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable():
        raise ClientError("CHARMM-GUI did not return a usable API token.")
    return token


def login():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ClientError("Run login interactively in your PowerShell or WSL terminal.")
    email = input("CHARMM-GUI email: ").strip()
    password = getpass.getpass("CHARMM-GUI password: ")
    if not email or not password:
        raise ClientError("Email and password are required.")
    credentials = {"email": email, "password": password}
    protected = dpapi(json.dumps(credentials).encode())
    token = new_token(credentials)
    save_private("account.dpapi", protected)
    save_private("session.token", token.encode())
    return {"authenticated": True, "automatic_reauthentication": True}


def refresh_token():
    try:
        protected = (STATE / "account.dpapi").read_bytes()
    except FileNotFoundError:
        raise ClientError("Run the CHARMM-GUI client login in your terminal first.") from None
    try:
        credentials = json.loads(dpapi(protected, decrypt=True))
    except (UnicodeError, ValueError):
        raise ClientError("Run CHARMM-GUI login again to replace the saved credentials.") from None
    token = new_token(credentials)
    save_private("session.token", token.encode())
    return token


def authenticated(endpoint, **kwargs):
    token_path = STATE / "session.token"
    try:
        token = token_path.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        token = refresh_token()
    try:
        return request(endpoint, token=token, **kwargs)
    except HTTPError as exc:
        if exc.code != 401:
            raise
        exc.close()
    # The service rejects a missing or expired token before executing the job.
    # Only an explicit authentication rejection is retried.
    return request(endpoint, token=refresh_token(), **kwargs)


def job_id(jobid):
    if not isinstance(jobid, str) or not re.fullmatch(r"[0-9]{1,30}", jobid):
        raise ClientError("Use the numeric CHARMM-GUI job ID as a string.")
    return jobid


def session_status():
    # A sentinel ID only checks access to the authenticated status endpoint.
    with authenticated("check_status", query={"jobid": "0"}) as response:
        json_response(response)
    return {"authenticated": True}


def job_status(jobid):
    with authenticated("check_status", query={"jobid": job_id(jobid)}) as response:
        return json_response(response)


def submit_bilayer(
    membrane_only=False, jobid=None, upper=None, lower=None, membtype=None,
    margin=20, wdist=22.5, ion_conc=0.15, ion_type="NaCl", ppm=False,
    clone_job=True, run_ffconverter=True,
):
    if membrane_only == bool(jobid):
        raise ClientError("Provide a PDB Reader job ID or select a membrane-only system.")
    if (membtype and (upper or lower)) or (not membtype and not (upper and lower)):
        raise ClientError("Choose one membrane preset or provide both leaflet compositions.")
    if membrane_only and ppm:
        raise ClientError("PPM orientation requires a protein job ID.")
    if not all(math.isfinite(value) and value > 0 for value in (margin, wdist)):
        raise ClientError("Box margin and water thickness must be positive and finite.")
    if not math.isfinite(ion_conc) or ion_conc < 0:
        raise ClientError("Ion concentration must be finite and nonnegative.")
    query = {"margin": margin, "wdist": wdist, "ion_conc": ion_conc, "ion_type": ion_type}
    if jobid:
        query["jobid"] = job_id(jobid)
    flags = {
        "membrane_only": membrane_only,
        "ppm": ppm,
        "clone_job": bool(jobid) and clone_job,
        "run_ffconverter": run_ffconverter,
    }
    query.update({key: "true" for key, enabled in flags.items() if enabled})
    form = {"membtype": membtype} if membtype else {"upper": upper, "lower": lower}
    try:
        with authenticated("quick_bilayer", query=query, form=form) as response:
            payload = json_response(response)
    except HTTPError as exc:
        if exc.code >= 500:
            raise ClientError(f"{error_message(exc)} Check the job list before retrying.") from None
        raise
    except (TimeoutError, URLError, HTTPException):
        raise ClientError("Connection interrupted during submission. Check the job list before retrying.") from None
    if str(payload.get("submitted")).lower() != "true" or not payload.get("jobid"):
        raise ClientError("CHARMM-GUI did not confirm submission. Check the job list before retrying.")
    return {"jobid": job_id(str(payload["jobid"])), "submitted": True}


def download_job(jobid, output_dir, lipid_names=None):
    jobid = job_id(jobid)
    directory = Path(output_dir)
    if not directory.is_absolute() or not directory.is_dir():
        raise ClientError("Choose an existing absolute output directory.")
    destination = directory / f"charmm-gui-{jobid}.tgz"
    if destination.exists():
        raise ClientError(f"Output already exists: {destination}")
    with authenticated("download", query={"jobid": jobid}) as response:
        if response.read(2) != b"\x1f\x8b":
            raise ClientError("CHARMM-GUI has not returned a gzip archive. Check job status.")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as handle:
            temporary = Path(handle.name)
            try:
                handle.write(b"\x1f\x8b")
                shutil.copyfileobj(response, handle)
                handle.close()
                size = temporary.stat().st_size
                expected = response.headers.get("Content-Length", "")
                if expected.isdecimal() and size != int(expected):
                    raise ClientError("CHARMM-GUI download was incomplete. Retry the download.")
                if WINDOWS:
                    temporary.rename(destination)
                else:
                    os.link(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
    receipt = {"jobid": jobid, "path": str(destination), "bytes": size}
    if lipid_names:
        try:
            receipt["membrane"] = membrane_view.result(str(destination), output_dir, lipid_names)
        except (OSError, ValueError) as error:
            receipt["preview_error"] = str(error)
    return receipt


def error_message(exc):
    if isinstance(exc, HTTPError):
        exc.close()
        return f"CHARMM-GUI returned HTTP {exc.code}."
    if isinstance(exc, (URLError, TimeoutError, HTTPException)):
        return "Could not complete the connection to CHARMM-GUI."
    return str(exc)


STRING = {"type": "string"}
BOOLEAN = {"type": "boolean"}
NUMBER = {"type": "number"}
LIPID_NAMES = {"type": "array", "items": STRING, "minItems": 1, "uniqueItems": True}


def tool(description, handler, properties=None, required=()):
    return description, handler, {
        "type": "object", "properties": properties or {},
        "required": list(required), "additionalProperties": False,
    }


TOOLS = {
    "session_status": tool("Verify the saved CHARMM-GUI login.", session_status),
    "job_status": tool("Check a CHARMM-GUI job by its ID.", job_status, {"jobid": STRING}, ("jobid",)),
    "submit_bilayer": tool(
        "Submit a Quick Bilayer job. Set membrane_only=true for a pure membrane or "
        "provide a PDB Reader jobid for a protein. Use membtype or both upper and lower "
        "ratios such as POPC:CHL1=3:2. Margin and wdist are in angstroms, ion_conc in M. "
        "Protein jobs are cloned and FF-Converter is enabled by default.",
        submit_bilayer,
        {
            "jobid": STRING, "membrane_only": BOOLEAN,
            "membtype": STRING, "upper": STRING, "lower": STRING,
            "margin": NUMBER, "wdist": NUMBER, "ion_conc": NUMBER, "ion_type": STRING,
            "ppm": BOOLEAN, "clone_job": BOOLEAN, "run_ffconverter": BOOLEAN,
        },
    ),
    "prepare_membrane_preview": tool(
        "Generate offline HTML and PNG of a schematic membrane before submission.",
        membrane_view.preview,
        {"output_dir": STRING, "width_nm": NUMBER, "headgroup_separation_nm": NUMBER},
        ("output_dir",),
    ),
    "prepare_membrane_result": tool(
        "Verify lipid counts and generate offline HTML and PNG from an existing downloaded bilayer.",
        membrane_view.result,
        {"source_path": STRING, "output_dir": STRING, "lipid_names": LIPID_NAMES},
        ("source_path", "output_dir", "lipid_names"),
    ),
    "download_job": tool(
        "Save a completed job archive in an existing absolute directory. Supply the "
        "recipe's lipid names to also generate HTML and PNG previews.",
        download_job, {"jobid": STRING, "output_dir": STRING, "lipid_names": LIPID_NAMES},
        ("jobid", "output_dir"),
    ),
}


def serve():
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            reply(None, error={"code": -32700, "message": "Invalid JSON"})
            continue
        if not isinstance(message, dict):
            reply(None, error={"code": -32600, "message": "Invalid request"})
            continue
        if "id" not in message:
            continue
        message_id = message["id"]
        method = message.get("method")
        params = message.get("params") or {}
        if not isinstance(params, dict):
            reply(message_id, error={"code": -32602, "message": "Expected an object for params"})
            continue
        if method == "initialize":
            version = params.get("protocolVersion")
            reply(message_id, result={
                "protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25") else "2025-06-18",
                "capabilities": {"tools": {}},
                "instructions": (
                    "Use session_status to check login. If needed, ask the user to run the "
                    "launcher login command in a terminal. Never request credentials in chat. "
                    "For a preview, call prepare_membrane_preview before submission. Submit "
                    "only when requested, retain the job ID, and check job_status until done "
                    "and hasTarFile is true. Check the website before retrying an uncertain "
                    "submission. Use an existing absolute output directory. Pass the original "
                    "lipid names to download_job for HTML and PNG previews. For existing "
                    "archives use prepare_membrane_result without submitting a job."
                ),
                "serverInfo": {"name": "charmm-gui", "version": "0.5.0"},
            })
        elif method == "ping":
            reply(message_id, result={})
        elif method == "tools/list":
            reply(message_id, result={"tools": [
                {"name": name, "description": description, "inputSchema": schema}
                for name, (description, _, schema) in TOOLS.items()
            ]})
        elif method == "tools/call" and isinstance(params.get("name"), str) and params["name"] in TOOLS:
            _, handler, _ = TOOLS[params["name"]]
            try:
                arguments = params.get("arguments", {})
                if not isinstance(arguments, dict):
                    raise ValueError("Tool arguments must be an object.")
                result = handler(**arguments)
                content = [{"type": "text", "text": json.dumps(result)}]
                png = result.get("membrane", result).get("previews", {}).get("png")
                if png and Path(png).stat().st_size <= 512 * 1024:
                    image = base64.b64encode(Path(png).read_bytes()).decode("ascii")
                    content.append({"type": "image", "data": image, "mimeType": "image/png"})
                reply(message_id, result={"content": content})
            except (ClientError, OSError, HTTPException, TypeError, ValueError) as exc:
                reply(message_id, result={
                    "isError": True, "content": [{"type": "text", "text": error_message(exc)}],
                })
        else:
            reply(message_id, error={"code": -32601, "message": "Method or tool not found"})


def reply(message_id, **payload):
    print(json.dumps({"jsonrpc": "2.0", "id": message_id, **payload}), flush=True)


def logout():
    for name in ("session.token", "account.dpapi"):
        (STATE / name).unlink(missing_ok=True)
    return {"authenticated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("login", "logout", "session", "serve"):
        commands.add_parser(name)
    commands.add_parser("setup-preview")
    commands.add_parser("status").add_argument("jobid")
    download = commands.add_parser("download")
    download.add_argument("jobid")
    download.add_argument("output_dir")
    download.add_argument("--lipid", dest="lipid_names", action="append")
    preview = commands.add_parser("preview")
    preview.add_argument("output_dir")
    preview.add_argument("--width-nm", type=float, default=4.0)
    preview.add_argument("--headgroup-separation-nm", type=float, default=3.8)
    result = commands.add_parser("membrane-result")
    result.add_argument("source_path")
    result.add_argument("output_dir")
    result.add_argument("lipid_names", nargs="+")
    bilayer = commands.add_parser("bilayer")
    for name in ("jobid", "membtype", "upper", "lower"):
        bilayer.add_argument(f"--{name}")
    bilayer.add_argument("--membrane-only", action="store_true")
    bilayer.add_argument("--ppm", action="store_true")
    bilayer.add_argument("--no-clone-job", dest="clone_job", action="store_false")
    bilayer.add_argument("--no-ffconverter", dest="run_ffconverter", action="store_false")
    bilayer.add_argument("--margin", type=float, default=20)
    bilayer.add_argument("--wdist", type=float, default=22.5)
    bilayer.add_argument("--ion-conc", type=float, default=0.15)
    bilayer.add_argument("--ion-type", default="NaCl")
    options = vars(parser.parse_args())
    command = options.pop("command")
    handlers = {
        "login": login, "logout": logout, "session": session_status, "serve": serve,
        "status": job_status, "download": download_job, "bilayer": submit_bilayer,
        "preview": membrane_view.preview, "membrane-result": membrane_view.result,
        "setup-preview": offline_preview.setup,
    }
    try:
        result = handlers[command](**options)
    except (ClientError, OSError, HTTPException, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, error_message(exc) + "\n")
    if result is not None:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
