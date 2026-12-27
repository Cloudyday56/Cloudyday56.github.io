/**
 * Compresses the models from furniture.py and decor.py for the site. Each becomes two files:
 * <name>.glb has the shape with small pictures, so the room can appear quickly, and
 * <name>-detail.glb has only the full pictures, which the site swaps in afterwards.
 * In an empty folder:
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

const NAMES = ["beanbag", "guitar", "desk", "chair", "plants", "bookshelf", "lounge", "easel", "computer", "pc", "extras", "curtains", "rug", "wall", "joinery"];
/** Picture quality, where it differs from 74. */
const QUALITY = {lounge: 66, rug: 50, extras: 64, beanbag: 58, wall: 68, joinery: 66};

const color = /baseColorTexture/, normal = /normalTexture/, surface = /metallicRoughnessTexture/;
const webp = (slots, quality, size) => textureCompress({encoder: sharp, targetFormat: "webp", slots, quality, ...(size && {resize: [size, size]})});

for (const name of NAMES) {
    const file = path.join(from, `${name}.glb`);
    if (!fs.existsSync(file)) continue;
    const save = async (document, out) => {
        await io.write(path.join(to, out), document);
        console.log(out, Math.round(fs.statSync(path.join(to, out)).size / 1024), "KB");
    };

    const small = await io.read(file);
    await small.transform(dedup(), prune(), webp(color, 72, 512), webp(normal, 62, 512), webp(surface, 50, 256), meshopt({encoder: MeshoptEncoder, level: "high"}));
    await save(small, `${name}.glb`);

    const detail = await io.read(file);
    await detail.transform(
        dedup(),
        prune(),
        webp(color, QUALITY[name] ?? 74, name === "rug" && 1536),
        webp(normal, {rug: 55, beanbag: 42}[name] ?? 78, name === "beanbag" ? 2048 : 1024),
        webp(surface, 55, 512),
    );
    const root = detail.getRoot();
    // Only the materials and their pictures stay
    for (const part of [...root.listScenes(), ...root.listNodes(), ...root.listMeshes(), ...root.listAccessors()]) part.dispose();
    await save(detail, `${name}-detail.glb`);
}
