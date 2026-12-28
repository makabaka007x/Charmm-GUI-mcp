const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const source = path.join(__dirname, "charmm-gui");
const home = os.homedir();
const plugins = path.join(home, ".agents", "plugins");
const marketplacePath = path.join(plugins, "marketplace.json");
const marketplaceTemplate = path.join(__dirname, ".agents", "plugins", "marketplace.json");

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
}

function install() {
  const { name, version } = readJson(path.join(source, "plugin.json"));
  const template = readJson(marketplaceTemplate);
  const marketplace = fs.existsSync(marketplacePath)
    ? readJson(marketplacePath)
    : { ...template, plugins: [] };
  if (!marketplace.name || !Array.isArray(marketplace.plugins)) {
    throw new Error(`Check the personal marketplace file at ${marketplacePath}.`);
  }

  const managedPrefix = "./.agents/plugins/charmm-gui-packages/";
  const prior = marketplace.plugins.find((plugin) => plugin.name === name);
  if (prior && !prior.source?.path?.startsWith(managedPrefix)) {
    throw new Error(`The personal marketplace already contains another ${name} source.`);
  }

  const targetRelative = `${managedPrefix}${version}`;
  fs.mkdirSync(plugins, { recursive: true });
  fs.cpSync(source, path.resolve(home, targetRelative), { recursive: true });
  const entry = {
    ...template.plugins[0],
    ...prior,
    source: { source: "local", path: targetRelative },
  };
  if (prior) {
    marketplace.plugins[marketplace.plugins.indexOf(prior)] = entry;
  } else {
    marketplace.plugins.push(entry);
  }
  const temporary = `${marketplacePath}.${process.pid}.tmp`;
  fs.writeFileSync(temporary, `${JSON.stringify(marketplace, null, 2)}\n`, { flag: "wx" });
  try {
    fs.renameSync(temporary, marketplacePath);
  } finally {
    fs.rmSync(temporary, { force: true });
  }

  const selector = `${name}@${marketplace.name}`;
  const command = process.platform === "win32" ? "codex.exe" : "codex";
  const result = spawnSync(command, ["plugin", "add", selector], { stdio: "inherit" });
  if (result.error || result.status !== 0) {
    throw new Error(`Marketplace saved. Complete the installation with: codex plugin add ${selector}`);
  }
  const launcher = path.join(source, "skills", "charmm-gui", "scripts", "launch.cjs");
  const preview = spawnSync(process.execPath, [launcher, "setup-preview"], { stdio: "inherit" });
  if (preview.error || preview.status !== 0) {
    console.error("HTML is available. Run setup-preview from the README to enable PNG.");
  }

}

try {
  install();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
