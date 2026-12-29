// Serves the production build the way the container does: `next start` does not support `output: standalone`.
import { cpSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const standalone = join(root, ".next", "standalone");
const server = join(standalone, "server.js");

if (!existsSync(server)) {
  console.error("No production build found. Run: npm run build");
  process.exit(1);
}
// The build leaves these two folders for the host to place beside the server.
cpSync(join(root, ".next", "static"), join(standalone, ".next", "static"), { recursive: true });
cpSync(join(root, "public"), join(standalone, "public"), { recursive: true });

const option = (flag, fallback) => {
  const at = process.argv.indexOf(flag);
  return at > 0 ? process.argv[at + 1] : fallback;
};
// HOSTNAME is set here because shells often export it as the machine's name.
process.env.HOSTNAME = option("-H", "127.0.0.1");
process.env.PORT = option("-p", process.env.PORT ?? "3000");
process.env.NODE_ENV = "production";
await import(pathToFileURL(server).href);
