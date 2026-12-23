// One dependency in both formats, and what the lock file names against what is installed.
//   npm install && node two_formats.mjs
import { execSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const sbom = (format) => JSON.parse(execSync(`npm sbom --sbom-format=${format}`, { stdio: ["ignore", "pipe", "ignore"] }));
const cdx = sbom("cyclonedx").components, spdx = sbom("spdx").packages;
const c = cdx.find((p) => p.name === "ini"), s = spdx.find((p) => p.name === "ini");
console.log(JSON.stringify({ name: c.name, version: c.version, purl: c.purl, hashes: c.hashes, licenses: c.licenses }));
console.log(JSON.stringify({ name: s.name, versionInfo: s.versionInfo, licenseDeclared: s.licenseDeclared,
  externalRefs: s.externalRefs, checksums: s.checksums }));
const locked = Object.keys(JSON.parse(readFileSync("package-lock.json")).packages).filter((p) => p);
const missing = locked.filter((p) => !existsSync(p));
console.log(`lock file ${locked.length}, installed ${cdx.length}, not installed ${missing.length},`,
  `of those for other platforms ${missing.filter((p) => p.includes("@img/sharp-")).length}`);
console.log("copied marked.umd.js listed:", JSON.stringify([cdx, spdx]).includes("marked"));
