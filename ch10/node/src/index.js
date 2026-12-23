const ini = require("ini");
const sharp = require("sharp");
const { marked } = require("./vendor/marked.umd.js");

console.log("ini", Object.keys(ini).length > 0, "sharp", Object.keys(sharp.versions).length, "libraries");
console.log(marked.parse("*vendored*").trim());
