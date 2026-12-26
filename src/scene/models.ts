import {useMemo} from "react";
import {useGLTF} from "@react-three/drei";
import {BufferAttribute, Mesh, type BufferGeometry, type Material, type MeshStandardMaterial} from "three";

/** Models built in Blender by art/furniture.py and art/decor.py, stored in public/. */
const MODELS = [
    "beanbag", "guitar", "desk", "chair", "plants", "bookshelf", "lounge", "easel", "computer", "pc", "extras", "curtains", "rug", "wall",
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
