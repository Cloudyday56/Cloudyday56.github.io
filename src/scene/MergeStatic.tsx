import {useEffect, useLayoutEffect, useRef, useState, type ReactNode} from "react";
import {useThree} from "@react-three/fiber";
import {InstancedMesh, Matrix4, Mesh, type BufferGeometry, type Group, type Material, type Object3D} from "three";
import {mergeGeometries} from "three/examples/jsm/utils/BufferGeometryUtils.js";
import {ignorePointer} from "./pointer";

function collect(object: Object3D, found: Mesh[]) {
    if (object.userData.live || !object.visible) return;
    if (object instanceof Mesh && !(object instanceof InstancedMesh) && !Array.isArray(object.material)) found.push(object);
    object.children.forEach((child) => collect(child, found));
}

function prepare(mesh: Mesh, toGroup: Matrix4) {
    const source = mesh.geometry as BufferGeometry;
    const geometry = source.index ? source.toNonIndexed() : source.clone();
    for (const name of Object.keys(geometry.attributes)) {
        if (!["position", "normal", "uv", "color"].includes(name)) geometry.deleteAttribute(name);
    }
    geometry.morphAttributes = {};
    geometry.clearGroups();
    return geometry.applyMatrix4(new Matrix4().multiplyMatrices(toGroup, mesh.matrixWorld));
}

/**
 * Goes up after each live update while developing. Merged shapes are copies, so
 * without a rebuild an edited object would keep its old look until a page reload.
 */
function useHotVersion() {
    const [version, setVersion] = useState(0);
    useEffect(() => {
        const hot = import.meta.hot;
        if (!hot) return;
        let timer: ReturnType<typeof setTimeout>;
        // React applies the new code a moment after this event.
        const update = () => {
            clearTimeout(timer);
            timer = setTimeout(() => setVersion((v) => v + 1), 150);
        };
        hot.on("vite:afterUpdate", update);
        return () => {
            clearTimeout(timer);
            hot.off("vite:afterUpdate", update);
        };
    }, []);
    return version;
}

/**
 * Joins all still parts that share a material into one mesh. The room has a few
 * hundred small pieces, and drawing them one by one is slow on phones.
 */
export const MergeStatic = ({children}: { children: ReactNode }) => {
    const group = useRef<Group>(null);
    const gl = useThree((s) => s.gl);
    const version = useHotVersion();

    useLayoutEffect(() => {
        const root = group.current;
        if (!root) return;
        root.updateWorldMatrix(true, true);
        const toGroup = root.matrixWorld.clone().invert();

        const batches = new Map<string, Mesh[]>();
        const parts: Mesh[] = [];
        collect(root, parts);
        for (const mesh of parts) {
            const hasUv = !!mesh.geometry.getAttribute("uv");
            const key = [(mesh.material as Material).uuid, mesh.castShadow, mesh.receiveShadow, hasUv].join();
            batches.set(key, [...(batches.get(key) ?? []), mesh]);
        }

        const undo: (() => void)[] = [];
        for (const batch of batches.values()) {
            if (batch.length < 2) continue;
            const pieces = batch.map((mesh) => prepare(mesh, toGroup));
            const merged = new Mesh(mergeGeometries(pieces), batch[0].material);
            pieces.forEach((piece) => piece.dispose());
            merged.castShadow = batch[0].castShadow;
            merged.receiveShadow = batch[0].receiveShadow;
            root.add(merged);
            const raycasts = batch.map((mesh) => mesh.raycast);
            batch.forEach((mesh) => {
                mesh.visible = false;
                mesh.raycast = ignorePointer;
            });
            undo.push(() => {
                root.remove(merged);
                merged.geometry.dispose();
                batch.forEach((mesh, i) => {
                    mesh.visible = true;
                    mesh.raycast = raycasts[i];
                });
            });
        }
        gl.shadowMap.needsUpdate = true;
        return () => undo.forEach((restore) => restore());
    }, [gl, version]);

    return <group key={version} ref={group}>{children}</group>;
};
