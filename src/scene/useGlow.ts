import {useEffect, type RefObject} from "react";
import {Color, Mesh, MeshStandardMaterial, type Material, type Object3D} from "three";

const GLOW = new Color("#ffb45a");

const glowing = new WeakMap<Material, Material>();

/** Materials are shared across the room, so a hovered object gets brighter copies. */
function glow(material: Material) {
    if (!(material instanceof MeshStandardMaterial)) return material;
    let copy = glowing.get(material) as MeshStandardMaterial | undefined;
    if (!copy) {
        copy = material.clone();
        // Not copied by clone(); swaying plants need them
        copy.onBeforeCompile = material.onBeforeCompile;
        copy.customProgramCacheKey = material.customProgramCacheKey;
        glowing.set(material, copy);
    }
    const lit = material.emissiveIntensity > 0 && material.emissive.getHex() !== 0;
    copy.emissive.copy(lit ? material.emissive : GLOW);
    copy.emissiveIntensity = lit ? material.emissiveIntensity + 0.3 : 0.22;
    return copy;
}

/** Brightens every part of an object while it is active. */
export function useGlow(object: RefObject<Object3D | null>, active: boolean) {
    useEffect(() => {
        if (!active || !object.current) return;
        const originals = new Map<Mesh, Mesh["material"]>();
        object.current.traverse((child) => {
            if (!(child instanceof Mesh)) return;
            originals.set(child, child.material);
            child.material = Array.isArray(child.material) ? child.material.map(glow) : glow(child.material);
        });
        return () => originals.forEach((original, mesh) => (mesh.material = original));
    }, [object, active]);
}
