const { spawn, spawnSync } = require("node:child_process");
const path = require("node:path");

const windows = process.platform === "win32";
const script = path.join(__dirname, "charmm_gui.py");
// Print a portable entry with an absolute path for the current agent host.
if (process.argv[2] === "config") {
  const format = process.argv[3] || "mcp";
  if (!["mcp", "copilot", "vscode"].includes(format) || process.argv.length > 4) {
    console.error("Usage: node launch.cjs config [mcp|copilot|vscode]");
    process.exit(2);
  }
  const server = { type: "stdio", command: "node", args: [__filename, "serve"] };
  if (format === "copilot") server.tools = ["*"];
  const key = format === "vscode" ? "servers" : "mcpServers";
  console.log(JSON.stringify({ [key]: { "charmm-gui": server } }, null, 2));
  process.exit(0);
}

const pythonCandidates = windows
  ? [["py.exe", "-3"], ["python.exe"]]
  : [["python3"]];

const interpreter = pythonCandidates.find(([command, ...args]) => {
  const result = spawnSync(command, [
    ...args, "-c", "import sys; sys.exit(sys.version_info < (3, 8))",
  ], { stdio: "ignore", windowsHide: true, timeout: 8000 });
  return result.status === 0;
});

if (!interpreter) {
  console.error("CHARMM-GUI needs Python 3.8 or later on the active Windows or WSL host.");
  process.exitCode = 1;
} else {
  const [command, ...args] = interpreter;
  const child = spawn(command, [...args, "-u", script, ...process.argv.slice(2)], {
    stdio: "inherit",
  });
  child.on("error", (error) => {
    console.error(`Could not start the CHARMM-GUI client. ${error.message}`);
    process.exitCode = 1;
  });
  child.on("exit", (code) => {
    process.exitCode = code ?? 1;
  });
}
