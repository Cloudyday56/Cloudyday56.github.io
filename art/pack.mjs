/**
 * Compresses the models from furniture.py and decor.py for the site. In an empty folder:
 *
 *     npm install @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer sharp
 *     node pack.mjs <folder with .glb files> <public folder>
 */
import fs from "node:fs";
import path from "node:path";
import {NodeIO} from "@gltf-transform/core";
import {ALL_EXTENSIONS} from "@gltf-transform/extensions";
import {dedup, meshopt, prune, textureCompress} from "@gltf-transform/functions";
import {MeshoptEncoder} from "meshoptimizer";
import sharp from "sharp";

const [from, to] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({"meshopt.encoder": MeshoptEncoder});

const NAMES = ["beanbag", "guitar", "desk", "chair", "plants", "bookshelf", "lounge", "easel", "computer", "pc", "extras", "curtains", "rug", "wall"];
/** Picture quality, where it differs from 74. */
const QUALITY = {lounge: 66, rug: 50, extras: 64, beanbag: 58, wall: 68};

for (const name of NAMES) {
    const file = path.join(from, `${name}.glb`);
    if (!fs.existsSync(file)) continue;
    const document = await io.read(file);
    const normal = /normalTexture/;
    await document.transform(
        dedup(),
        prune(),
        textureCompress({encoder: sharp, targetFormat: "webp", slots: /baseColorTexture/, quality: QUALITY[name] ?? 74, ...(name === "rug" && {resize: [1536, 1536]})}),
        textureCompress({encoder: sharp, targetFormat: "webp", slots: normal, quality: {rug: 55, beanbag: 42}[name] ?? 78, resize: name === "beanbag" ? [2048, 2048] : [1024, 1024]}),
        textureCompress({encoder: sharp, targetFormat: "webp", slots: /metallicRoughnessTexture/, quality: 55, resize: [512, 512]}),
        meshopt({encoder: MeshoptEncoder, level: "high"}),
    );
    const out = path.join(to, `${name}.glb`);
    await io.write(out, document);
    console.log(name, Math.round(fs.statSync(out).size / 1024), "KB");
}
