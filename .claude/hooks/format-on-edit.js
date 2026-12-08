// PostToolUse hook: run Prettier on the single file Claude just edited or wrote.
// Claude Code passes the tool call as JSON on stdin; the file path is tool_input.file_path.
// (There is no $CLAUDE_FILE_PATH variable: with it empty, `prettier --write ""` formats the whole repo.)
const { execFileSync } = require("child_process");
const path = require("path");

let raw = "";
process.stdin.on("data", (chunk) => (raw += chunk));
process.stdin.on("end", () => {
  let file;
  try {
    file = JSON.parse(raw).tool_input?.file_path;
  } catch {
    return; // not our input; never block Claude
  }
  if (!file || !/\.(js|ts|vue|css|json)$/.test(file)) return;

  const root = process.env.CLAUDE_PROJECT_DIR || process.cwd();
  const prettier = path.join(root, "client", "node_modules", "prettier", "bin", "prettier.cjs");
  try {
    execFileSync(process.execPath, [prettier, "--write", file], { stdio: "ignore" });
  } catch {
    // formatting failures must not block Claude
  }
});
