import { copyFileSync, mkdirSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
mkdirSync("public", { recursive: true });
copyFileSync("../data/snapshots.json", "public/snapshots.json");
const result = spawnSync(
  process.execPath,
  ["node_modules/next/dist/bin/next", process.argv[2] || "build", "--webpack"],
  {
    stdio: "inherit",
    env: { ...process.env, NEXT_PUBLIC_STATIC_DEMO: "1" },
  },
);
if (result.status === 0 && process.argv[2] !== "dev")
  writeFileSync("out/.nojekyll", "");
process.exit(result.status ?? 1);
