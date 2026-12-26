import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const root = process.cwd();
const web = resolve(root, "web");
const dist = resolve(root, "dist");

await mkdir(dist, { recursive: true });
const html = await readFile(resolve(web, "hunter.html"), "utf8");
await writeFile(resolve(dist, "index.html"), html);
await cp(resolve(web, "manifest.webmanifest"), resolve(dist, "manifest.webmanifest"));
await mkdir(resolve(dist, "icons"), { recursive: true });
await cp(resolve(web, "icons/hunter.svg"), resolve(dist, "icons/hunter.svg"));

console.log("Prepared HUNTER AI Android web bundle.");
