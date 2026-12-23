// How much of a new file can be assembled from the old one? Uses electron-builder's own chunker.
// Setup:  npm install app-builder-lib@27.0.0-alpha.18
// Use:    node blocks.mjs old-file new-file
import { pathToFileURL } from "node:url"
import { createHash } from "node:crypto"
import path from "node:path"
import { gzipSync } from "node:zlib"

const root = process.env.NODE_MODULES ?? path.resolve("node_modules")
const chunker = path.join(root, "app-builder-lib/dist/targets/blockmap/blockmap.js")
const { chunkFile } = await import(pathToFileURL(chunker).href)

async function blocksOf(file) {
  const blocks = []
  await chunkFile(file, undefined, chunk =>
    blocks.push({ hash: createHash("sha256").update(chunk).digest("base64").slice(0, 24), size: chunk.length }))
  return blocks
}

const [oldFile, newFile] = process.argv.slice(2)
const old = new Set((await blocksOf(oldFile)).map(b => b.hash))
const blocks = await blocksOf(newFile)
const total = blocks.reduce((sum, b) => sum + b.size, 0)
const fetched = blocks.filter(b => !old.has(b.hash)).reduce((sum, b) => sum + b.size, 0)
const map = gzipSync(JSON.stringify({ checksums: blocks.map(b => b.hash), sizes: blocks.map(b => b.size) }))
console.log(`new file ${total} bytes in ${blocks.length} blocks, block map ${map.length} bytes, ` +
  `to download ${fetched} bytes (${(100 * fetched / total).toFixed(1)}%)`)
