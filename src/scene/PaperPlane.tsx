import {useEffect, useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {
    BufferGeometry,
    DoubleSide,
    Float32BufferAttribute,
    MathUtils,
    Matrix4,
    MeshBasicMaterial,
    Vector3,
    type Group,
    type InstancedMesh,
    type PerspectiveCamera,
} from "three";
import {dayNight} from "./dayNight";
import {ignorePointer} from "./pointer";

/** How far behind the room it flies, in front of the camera. */
const DEPTH = 50;
/** Seconds to cross the page, and the wait before the next one. */
const CROSSING = 15;
const WAIT = [7, 15];
/** The trail of dashes behind it, and the time between them. */
const DASHES = 40;
const SPACING = 0.0068;

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

/** A folded dart pointing along +x. Each fold has its own tone. */
function dart() {
    const nose = [1.1, 0, 0];
    const keel = [-0.9, -0.42, 0];
    const folds: [number[], number[], number[], string][] = [
        [nose, [-0.9, 0.1, 0.07], [-0.95, 0.22, 0.78], "wing"],
        [nose, [-0.9, 0.1, -0.07], [-0.95, 0.22, -0.78], "far"],
        [nose, [-0.9, 0.1, 0.07], keel, "body"],
        [nose, [-0.9, 0.1, -0.07], keel, "body"],
    ];
    const tones: Record<string, number[]> = {wing: [1, 0.98, 0.93], far: [0.93, 0.83, 0.68], body: [0.76, 0.58, 0.4]};
    const geometry = new BufferGeometry();
    geometry.setAttribute("position", new Float32BufferAttribute(folds.flatMap(([a, b, c]) => [...a, ...b, ...c]), 3));
    geometry.setAttribute("color", new Float32BufferAttribute(folds.flatMap(([, , , tone]) => [...tones[tone], ...tones[tone], ...tones[tone]]), 3));
    return geometry;
}

/** Where it is after a share t of the crossing: gentle waves, and one loop on the way. */
function path(t: number, width: number, height: number, to: Vector3) {
    const loop = MathUtils.smootherstep(t, 0.6, 0.8) * Math.PI * 2;
    const size = height * 0.13;
    return to.set(
        (t * 2 - 1) * (width + 3) + Math.sin(loop) * size,
        Math.sin(t * 7) * height * 0.07 + (1 - Math.cos(loop)) * size,
        0,
    );
}

/** By day, a paper plane now and then glides past behind the room. The night has shooting stars instead. */
const PaperPlane = () => {
    const anchor = useRef<Group>(null);
    const plane = useRef<Group>(null);
    const dashes = useRef<InstancedMesh>(null);
    const flight = useRef({start: 3, level: 0.62, direction: 1});
    const {geometry, material, trail, here, next, matrix} = useMemo(() => ({
        geometry: dart(),
        material: new MeshBasicMaterial({vertexColors: true, side: DoubleSide, toneMapped: false, transparent: true}),
        trail: new MeshBasicMaterial({color: "#bf8a52", toneMapped: false, transparent: true, depthWrite: false}),
        here: new Vector3(),
        next: new Vector3(),
        matrix: new Matrix4(),
    }), []);

    useEffect(() => () => [geometry, material, trail].forEach((item) => item.dispose()), [geometry, material, trail]);

    useFrame(({camera, clock}) => {
        if (!anchor.current || !plane.current || !dashes.current) return;
        const f = flight.current;
        const t = (clock.elapsedTime - f.start) / CROSSING;
        // The trail is still leaving when the plane has gone.
        if (t > 1 + DASHES * SPACING) {
            f.start = clock.elapsedTime + MathUtils.randFloat(WAIT[0], WAIT[1]);
            f.level = MathUtils.randFloat(0.45, 0.72);
            f.direction = Math.random() < 0.5 ? 1 : -1;
        }
        const strength = 1 - dayNight.mix;
        anchor.current.visible = t > 0 && strength > 0.02 && !reducedMotion.matches;
        if (!anchor.current.visible) return;

        const {fov, aspect} = camera as PerspectiveCamera;
        const height = Math.tan(MathUtils.degToRad(fov / 2)) * DEPTH;
        const width = height * aspect;
        anchor.current.position.copy(camera.position);
        anchor.current.quaternion.copy(camera.quaternion);
        anchor.current.scale.x = f.direction;
        material.opacity = strength;
        trail.opacity = strength * 0.55;

        path(t, width, height, here);
        path(t + 0.002, width, height, next);
        plane.current.position.set(here.x, here.y + f.level * height, -DEPTH);
        const heading = Math.atan2(next.y - here.y, next.x - here.x);
        plane.current.rotation.set(0, 0, heading);

        // Dashes stay where they were dropped, and shrink as they age.
        const newest = Math.floor(t / SPACING);
        for (let i = 0; i < DASHES; i++) {
            const at = (newest - i) * SPACING - 0.012;
            const age = (t - at) / (DASHES * SPACING);
            path(at, width, height, here);
            path(at + 0.002, width, height, next);
            const size = at < 0 || at > 1 ? 0 : Math.max(0, 1 - age) ** 0.7;
            matrix.makeRotationZ(Math.atan2(next.y - here.y, next.x - here.x));
            matrix.scale(new Vector3(size, size, 1)).setPosition(here.x, here.y + f.level * height, -DEPTH - 0.5);
            dashes.current.setMatrixAt(i, matrix);
        }
        dashes.current.instanceMatrix.needsUpdate = true;
    });

    return (
        <group ref={anchor} visible={false}>
            <group ref={plane}>
                {/* Tipped towards the viewer, so the top of the wings shows */}
                <mesh geometry={geometry} material={material} rotation-x={0.5} scale={0.68} raycast={ignorePointer} frustumCulled={false}/>
            </group>
            <instancedMesh ref={dashes} args={[undefined, undefined, DASHES]} material={trail} raycast={ignorePointer} frustumCulled={false}>
                <planeGeometry args={[0.18, 0.055]}/>
            </instancedMesh>
        </group>
    );
};

export default PaperPlane;
