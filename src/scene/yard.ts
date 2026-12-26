import {Matrix4, PerspectiveCamera, SRGBColorSpace, Texture, TextureLoader, Vector3} from "three";

/**
 * The backyards outside the window. They are rendered with Blender by
 * art/backyards.py, whose camera and measurements must match the ones here.
 * To add a garden, render it there and add its name to this list.
 * The first one is shown when the page opens.
 */
const YARDS = ["western", "japanese", "mediterranean"];
export const YARD_COUNT = YARDS.length;

/** Edges of the yard, in the room's coordinates. */
export const YARD = {ground: -0.1, back: -7.2, side: -6.5, treePlane: -6.3};

/** Turns a point in the room's coordinates into a place on the pictures. */
export const yardProjection = (() => {
    const camera = new PerspectiveCamera(17.38, 2, 1, 60);
    // 34 degrees wide on a 2:1 picture
    camera.fov = (2 * Math.atan(Math.tan((17 * Math.PI) / 180) / 2) * 180) / Math.PI;
    camera.position.set(10.2, 4.9, 10.2);
    camera.lookAt(new Vector3(-5, 0.95, -1.6));
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    return new Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
})();

/** The yard and the tree in front of it. */
export type YardPictures = [yard: Texture, tree: Texture];

const loader = new TextureLoader();
const cache = new Map<string, Promise<YardPictures>>();

async function load(name: string) {
    const texture = await loader.loadAsync(`/garden-${name}.webp`);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 4;
    return texture;
}

/** Day and night are fetched separately, so the first view arrives sooner. */
export function loadYard(index: number, time: "day" | "night") {
    const key = `${YARDS[index]}-${time}`;
    let pictures = cache.get(key);
    if (!pictures) {
        pictures = Promise.all([load(key), load(`${YARDS[index]}-tree-${time}`)]);
        pictures.catch(() => cache.delete(key));
        cache.set(key, pictures);
    }
    return pictures;
}
