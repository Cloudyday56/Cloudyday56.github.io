import type {ThreeEvent} from "@react-three/fiber";
import type {Object3D} from "three";

/** Pointer travel, in pixels, above which a press counts as a drag. */
export const DRAG_LIMIT = 6;

/** Raycasting also hits hidden objects, so check the whole parent chain. */
export function isShown(object: Object3D) {
    for (let o: Object3D | null = object; o; o = o.parent) {
        if (!o.visible) return false;
    }
    return true;
}

function block(e: ThreeEvent<MouseEvent>) {
    if (isShown(e.object)) e.stopPropagation();
}

/** For decoration that clicks should pass through. */
export const ignorePointer = () => {};

/** Stops visitors clicking or hovering objects through walls and furniture. */
export const blockPointer = {onClick: block, onPointerOver: block};
