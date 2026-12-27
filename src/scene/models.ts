import {useMemo} from "react";
import {useGLTF} from "@react-three/drei";
import {
    BufferAttribute,
    Mesh,
    MeshStandardMaterial,
    type BufferGeometry,
    type Material,
    type Texture,
    type WebGLRenderer,
} from "three";
import {GLTFLoader} from "three/examples/jsm/loaders/GLTFLoader.js";

/**
 * Models built in Blender by art/furniture.py and art/decor.py, stored in public/. Each has a small
 * file that is enough to show the room, and a -detail file with its full pictures; see loadDetails.
 */
const MODELS = [
    "beanbag", "guitar", "desk", "chair", "plants", "bookshelf", "lounge", "easel", "computer", "pc", "extras", "curtains", "rug", "wall", "joinery",
] as const;
export type ModelName = (typeof MODELS)[number];

const isTouch = window.matchMedia("(pointer: coarse)").matches;
const url = (name: ModelName) => `/${name}.glb`;

/** Files hold compact whole numbers; MergeStatic needs plain ones, in the model's own space. */
function unpack(mesh: Mesh) {
    const geometry: BufferGeometry = mesh.geometry.clone();
    for (const [name, attribute] of Object.entries(geometry.attributes)) {
        const {count, itemSize} = attribute;
        const plain = new BufferAttribute(new Float32Array(count * itemSize), itemSize);
        for (let i = 0; i < count; i++) {
            for (let c = 0; c < itemSize; c++) plain.setComponent(i, c, attribute.getComponent(i, c));
        }
        geometry.setAttribute(name, plain);
    }
    mesh.updateWorldMatrix(true, false);
    return geometry.applyMatrix4(mesh.matrixWorld);
}

const unpacked = new Map<ModelName, Map<string, { geometry: BufferGeometry; material: Material }>>();

/** The parts of a model by name. */
export function useModel(name: ModelName) {
    const {scene} = useGLTF(url(name), false, true);
    return useMemo(() => {
        const known = unpacked.get(name);
        if (known) return known;
        const parts = new Map<string, { geometry: BufferGeometry; material: Material }>();
        scene.traverse((object) => {
            if (!(object instanceof Mesh)) return;
            const material = object.material as MeshStandardMaterial;
            for (const map of [material.map, material.normalMap]) if (map) map.anisotropy = isTouch ? 2 : 8;
            parts.set(object.name, {geometry: unpack(object), material});
        });
        unpacked.set(name, parts);
        return parts;
    }, [scene, name]);
}

for (const name of MODELS) useGLTF.preload(url(name), false, true);

/** What the visitor sees largest or can zoom in on comes first. */
const DETAIL_ORDER: ModelName[] = [
    "rug", "beanbag", "easel", "wall", "computer", "bookshelf", "joinery", "guitar", "chair", "desk", "lounge", "curtains", "plants", "pc", "extras",
];
const detailed = new Set<ModelName>();

const picturesOf = (material: Material) => (material instanceof MeshStandardMaterial
    ? [material.map, material.normalMap, material.roughnessMap] : []);

const pause = (time: number) => new Promise((done) => setTimeout(done, time));

/**
 * Swaps in the full pictures, one model at a time so the room never stutters. The textures
 * themselves stay the same objects, so every copy of a material is updated as well.
 */
export async function loadDetails(gl: WebGLRenderer, signal: AbortSignal) {
    const loader = new GLTFLoader();
    const load = async (name: ModelName) => {
        const {parser} = await loader.loadAsync(`/${name}-detail.glb`);
        return await parser.getDependencies("material") as Material[];
    };
    const names = DETAIL_ORDER.filter((name) => !detailed.has(name));
    let next = names[0] && load(names[0]).catch(() => null);
    for (const [i, name] of names.entries()) {
        const materials = await next;
        if (signal.aborted) return;
        // The following one downloads while this one is put in place
        const following = names[i + 1];
        if (following) next = load(following).catch(() => null);
        const parts = unpacked.get(name);
        // If one cannot be loaded, the small pictures simply stay
        if (!materials || !parts) continue;
        const done = new Set<Texture>();
        for (const {material} of parts.values()) {
            const full = materials.find((other) => other.name === material.name);
            if (!full) continue;
            const pictures = picturesOf(full);
            for (const [j, texture] of picturesOf(material).entries()) {
                const better = pictures[j];
                if (!texture || !better || done.has(texture)) continue;
                done.add(texture);
                texture.dispose();
                texture.image = better.image;
                texture.needsUpdate = true;
                gl.initTexture(texture);
                await pause(30);
                if (signal.aborted) return;
            }
        }
        detailed.add(name);
    }
}
