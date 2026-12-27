/**
 * Packs what gardens.py made into one compact file per garden, public/garden-<name>.glb.
 * Set up like pack.mjs, in the same folder:
 *
 *     node pack-gardens.mjs <output folder of gardens.py> <public folder> [garden ...]
 */
import fs from "node:fs";
import path from "node:path";
import {Document, NodeIO, Primitive} from "@gltf-transform/core";
import {ALL_EXTENSIONS, EXTMeshoptCompression, EXTTextureWebP, KHRMeshQuantization} from "@gltf-transform/extensions";
import {MeshoptEncoder} from "meshoptimizer";
import sharp from "sharp";

const [from, to, ...only] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({"meshopt.encoder": MeshoptEncoder});

/** Light is stored as a square root, which keeps dark parts smooth. Must match src/scene/garden.ts. */
const BRIGHTEST = {day: 2.6, night: 4};

const byte = (value) => Math.round(Math.min(1, Math.max(0, value)) * 255);
const srgb = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

for (const name of only.length ? only : fs.readdirSync(from).filter((entry) => fs.existsSync(path.join(from, entry, "garden.json")))) {
    const read = (part, Kind = Float32Array) => {
        const file = fs.readFileSync(path.join(from, name, `${part}.bin`));
        return new Kind(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength));
    };
    const info = JSON.parse(fs.readFileSync(path.join(from, name, "garden.json"), "utf8"));
    const doc = new Document();
    doc.createExtension(KHRMeshQuantization).setRequired(true);
    doc.createExtension(EXTTextureWebP).setRequired(true);
    doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({method: EXTMeshoptCompression.EncoderMethod.QUANTIZE});
    const buffer = doc.createBuffer();
    const scene = doc.createScene(name).setExtras({
        ...Object.fromEntries(["glows", "spots", "waters", "falls", "drift", "grass", "columns", "rows"].flatMap((key) => (info[key] === undefined ? [] : [[key, info[key]]]))),
    });
    const accessor = (array, type) => doc.createAccessor().setBuffer(buffer).setArray(array).setType(type);

    /** Places as whole numbers between the lowest and highest, which the node turns back into metres. */
    const add = (label, places, mode, attributes, indices) => {
        const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
        places.forEach((v, i) => {
            low[i % 3] = Math.min(low[i % 3], v);
            high[i % 3] = Math.max(high[i % 3], v);
        });
        const size = low.map((v, i) => high[i] - v || 1);
        const short = Uint16Array.from(places, (v, i) => Math.round(((v - low[i % 3]) / size[i % 3]) * 65535));
        const primitive = doc.createPrimitive().setMode(mode).setAttribute("POSITION", accessor(short, "VEC3").setNormalized(true));
        for (const [key, value] of Object.entries(attributes)) primitive.setAttribute(key, value);
        if (indices) primitive.setIndices(accessor(indices, "SCALAR"));
        scene.addChild(doc.createNode(label).setMesh(doc.createMesh(label).addPrimitive(primitive)).setTranslation(low).setScale(size));
    };

    // Solid parts: join equal corners and put them in the order that packs best
    {
        const place = read("hard-position"), uv = read("hard-uv"), index = read("hard-index", Uint32Array);
        const known = new Map();
        const kept = [];
        const joined = index.map((i) => {
            const key = [...place.subarray(i * 3, i * 3 + 3), ...uv.subarray(i * 2, i * 2 + 2)].map((v) => Math.round(v * 20000)).join();
            let at = known.get(key);
            if (at === undefined) {
                known.set(key, at = kept.length);
                kept.push(i);
            }
            return at;
        });
        const flat = [];
        for (let i = 0; i < joined.length; i += 3) {
            const [a, b, c] = joined.subarray(i, i + 3);
            if (a !== b && b !== c && a !== c) flat.push(a, b, c);
        }
        const ordered = Uint32Array.from(flat);
        const [remap, count] = MeshoptEncoder.reorderMesh(ordered, true, true);
        const places = new Float32Array(count * 3), uvs = new Uint16Array(count * 2);
        kept.forEach((source, old) => {
            const at = remap[old];
            if (at === 0xffffffff) return;
            places.set(place.subarray(source * 3, source * 3 + 3), at * 3);
            uvs.set([Math.round(uv[source * 2] * 65535), Math.round(uv[source * 2 + 1] * 65535)], at * 2);
        });
        console.log("solid:", count, "corners,", ordered.length / 3, "triangles");
        add("hard", places, Primitive.Mode.TRIANGLES, {TEXCOORD_0: accessor(uvs, "VEC2").setNormalized(true)}, count < 65536 ? Uint16Array.from(ordered) : ordered);
    }

    const light = (part, time) => {
        const values = read(`${part}-${time}`);
        const out = new Uint8Array((values.length / 3) * 4).fill(255);
        values.forEach((v, i) => {
            out[Math.floor(i / 3) * 4 + (i % 3)] = byte(Math.sqrt(Math.max(0, v) / BRIGHTEST[time]));
        });
        return accessor(out, "VEC4").setNormalized(true);
    };

    const shape = read("card-shape");
    const shapes = new Uint8Array((shape.length / 3) * 4);
    for (let i = 0; i < shape.length / 3; i++) shapes.set([byte(shape[i * 3]), shape[i * 3 + 1], byte(shape[i * 3 + 2]), 0], i * 4);
    add("cards", read("card-position"), Primitive.Mode.POINTS, {
        _TURN: accessor(Int8Array.from(read("card-turn"), (v) => Math.round(v * 127)), "VEC4").setNormalized(true),
        _SHAPE: accessor(shapes, "VEC4"),
        _DAY: light("card", "day"),
        _NIGHT: light("card", "night"),
    });
    add("grass", read("grass-position"), Primitive.Mode.POINTS, {_DAY: light("grass", "day"), _NIGHT: light("grass", "night")});

    // Pictures. Files only keep those that belong to a material, so one holds them all; the site never draws with it
    const holder = doc.createMaterial("pictures");
    const picture = async (label, slot, image, quality, more) => {
        const data = await image.webp({quality, effort: 6, smartSubsample: true, ...more}).toBuffer();
        console.log(label, Math.round(data.length / 1024), "KB");
        holder[`set${slot}Texture`](doc.createTexture(label).setMimeType("image/webp").setImage(data));
    };
    const raw = (part, convert) => {
        const values = read(part);
        const size = Math.sqrt(values.length / 3);
        return sharp(Buffer.from(Uint8Array.from(values, convert)), {raw: {width: size, height: size, channels: 3}});
    };
    await picture("color", "BaseColor", raw("color", (v) => byte(srgb(Math.max(0, v)))), 62);
    await picture("day", "Emissive", raw("day", (v) => byte(Math.sqrt(Math.max(0, v) / BRIGHTEST.day))), 72);
    await picture("night", "Occlusion", raw("night", (v) => byte(Math.sqrt(Math.max(0, v) / BRIGHTEST.night))), 72);
    {
        // Clear parts take the colour of the leaves next to them, so edges do not turn dark from afar
        const width = info.columns * info.cell, height = info.rows * info.cell;
        const sheet = sharp(path.join(from, name, "leaves.png")).resize(width, height, {kernel: "mitchell"});
        const data = await sheet.raw().toBuffer();
        const alpha = Uint8Array.from({length: width * height}, (_, i) => data[i * 4 + 3]);
        const solid = Uint8Array.from({length: width * height * 3}, (_, i) => (data[Math.floor(i / 3) * 4 + (i % 3)] * alpha[Math.floor(i / 3)]) / 255);
        const blurred = (values, channels, sigma) => sharp(values, {raw: {width, height, channels}})
            .blur(sigma).toColourspace(channels === 1 ? "b-w" : "srgb").raw().toBuffer();
        const filled = Uint8Array.from(alpha, (v) => (v > 100 ? 1 : 0));
        for (const sigma of [1.5, 4, 12, 40]) {
            const [colors, cover] = await Promise.all([blurred(solid, 3, sigma), blurred(alpha, 1, sigma)]);
            for (let i = 0; i < filled.length; i++) {
                if (filled[i] || cover[i] < 30) continue;
                filled[i] = 1;
                for (let c = 0; c < 3; c++) data[i * 4 + c] = Math.min(255, (colors[i * 3 + c] * 255) / cover[i]);
            }
        }
        // One step above clear, or the picture format would drop the colour again
        for (let i = 3; i < data.length; i += 4) data[i] = Math.max(2, data[i]);
        await picture("leaves", "Normal", sharp(data, {raw: {width, height, channels: 4}}), 74, {alphaQuality: 70});
    }

    const out = path.join(to, `garden-${name}.glb`);
    await io.write(out, doc);
    console.log(path.basename(out), Math.round(fs.statSync(out).size / 1024), "KB");
}
