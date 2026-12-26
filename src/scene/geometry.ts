import {
    BufferGeometry,
    CatmullRomCurve3,
    ExtrudeGeometry,
    Float32BufferAttribute,
    Matrix4,
    Path,
    Shape,
    SphereGeometry,
    TubeGeometry,
    Vector3,
} from "three";
import {mergeGeometries, mergeVertices} from "three/examples/jsm/utils/BufferGeometryUtils.js";

const smooth = (a: number, b: number, x: number) => {
    const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
    return t * t * (3 - 2 * t);
};

/** A pointed leaf that starts at the origin, grows along +y and droops towards +z. */
function leaf(length: number, width: number, droop: number) {
    const positions: number[] = [];
    const index: number[] = [];
    const steps = 9;
    for (let i = 0; i <= steps; i++) {
        const t = i / steps;
        const half = (width / 2) * Math.sin(Math.PI * Math.pow(t, 0.75)) + 0.002;
        const angle = droop * t;
        const y = droop ? (Math.sin(angle) / droop) * length : t * length;
        const z = droop ? ((1 - Math.cos(angle)) / droop) * length : 0;
        // The midrib sits lower than the edges, so each half catches light differently.
        positions.push(-half, y, z + half * 0.35, 0, y, z, half, y, z + half * 0.35);
        if (i < steps) {
            const a = i * 3;
            index.push(a, a + 1, a + 3, a + 1, a + 4, a + 3, a + 1, a + 2, a + 4, a + 2, a + 5, a + 4);
        }
    }
    const geometry = new BufferGeometry();
    geometry.setAttribute("position", new Float32BufferAttribute(positions, 3));
    geometry.setIndex(index);
    geometry.computeVertexNormals();
    return geometry;
}

export interface LeafSpec {
    /** Where the leaf starts. */
    at: [number, number, number];
    turn: number;
    lean: number;
    length: number;
    width: number;
    droop: number;
}

/** All leaves of a plant in one geometry, so a plant costs one draw. */
export function foliage(leaves: LeafSpec[]) {
    return mergeGeometries(leaves.map(({at, turn, lean, length, width, droop}) =>
        leaf(length, width, droop)
            .applyMatrix4(new Matrix4().makeRotationX(lean))
            .applyMatrix4(new Matrix4().makeRotationY(turn))
            .applyMatrix4(new Matrix4().makeTranslation(...at)),
    ));
}

/** A slouchy bean bag: a flattened sphere with a raised back, a dented seat and soft folds. */
export function beanbag() {
    const sphere = new SphereGeometry(1, 56, 40);
    sphere.deleteAttribute("uv");
    sphere.deleteAttribute("normal");
    const geometry = mergeVertices(sphere, 1e-4);
    const p = geometry.getAttribute("position");
    const peak = new Vector3();
    for (let i = 0; i < p.count; i++) {
        const x = p.getX(i);
        const y = p.getY(i);
        const z = p.getZ(i);
        const back = smooth(0.15, -0.75, z);
        const seat = Math.exp(-(x * x * 2.6 + (z - 0.18) ** 2 * 4));
        const spread = 1 + 0.1 * smooth(0.3, -0.6, y);
        const fold = 1 + 0.014 * Math.sin(Math.atan2(z, x) * 9 + y * 3) * (1 - y * y);
        const height = y > 0
            ? 0.3 + y * (0.22 + 0.42 * back) - 0.13 * seat * smooth(0.1, 0.8, y)
            : 0.3 + Math.max(y * 0.42, -0.3);
        p.setXYZ(i, x * 0.56 * spread * fold, height, z * 0.56 * spread * fold - 0.1 * back * Math.max(0, y));
        if (p.getY(i) > peak.y) peak.fromBufferAttribute(p, i);
    }
    geometry.computeVertexNormals();
    return {geometry, peak};
}

/** Classical guitar outline: 0.49 m body, bouts 0.37 / 0.28 m, waist 0.235 m. */
function guitarOutline() {
    const s = new Shape();
    s.moveTo(0, 0);
    s.bezierCurveTo(0.12, 0, 0.185, 0.05, 0.185, 0.14);
    s.bezierCurveTo(0.185, 0.22, 0.1175, 0.235, 0.1175, 0.3);
    s.bezierCurveTo(0.1175, 0.345, 0.14, 0.35, 0.14, 0.4);
    s.bezierCurveTo(0.14, 0.465, 0.09, 0.49, 0, 0.49);
    s.bezierCurveTo(-0.09, 0.49, -0.14, 0.465, -0.14, 0.4);
    s.bezierCurveTo(-0.14, 0.35, -0.1175, 0.345, -0.1175, 0.3);
    s.bezierCurveTo(-0.1175, 0.235, -0.185, 0.22, -0.185, 0.14);
    s.bezierCurveTo(-0.185, 0.05, -0.12, 0, 0, 0);
    return s;
}

export const SOUND_HOLE = {y: 0.335, radius: 0.043};

export function guitarBody() {
    const body = new ExtrudeGeometry(guitarOutline(), {depth: 0.092, bevelEnabled: false, curveSegments: 24});

    const face = guitarOutline();
    const hole = new Path();
    hole.absarc(0, SOUND_HOLE.y, SOUND_HOLE.radius, 0, Math.PI * 2, true);
    face.holes.push(hole);
    const top = new ExtrudeGeometry(face, {depth: 0.004, bevelEnabled: false, curveSegments: 24});

    const edge = guitarOutline().getSpacedPoints(90).slice(0, -1).map(({x, y}) => new Vector3(x, y, 0));
    const binding = new TubeGeometry(new CatmullRomCurve3(edge, true), 180, 0.0032, 6, true);
    return {body, top, binding};
}

/** The slotted headstock of a classical guitar, starting at the nut. */
export function guitarHead() {
    const s = new Shape();
    s.moveTo(-0.026, 0);
    s.lineTo(0.026, 0);
    s.lineTo(0.036, 0.035);
    s.lineTo(0.036, 0.175);
    s.quadraticCurveTo(0.018, 0.176, 0.012, 0.188);
    s.quadraticCurveTo(0, 0.196, -0.012, 0.188);
    s.quadraticCurveTo(-0.018, 0.176, -0.036, 0.175);
    s.lineTo(-0.036, 0.035);
    s.closePath();
    for (const x of [-0.0175, 0.0175]) {
        const slot = new Path();
        slot.moveTo(x - 0.0065, 0.045);
        slot.lineTo(x - 0.0065, 0.155);
        slot.lineTo(x + 0.0065, 0.155);
        slot.lineTo(x + 0.0065, 0.045);
        slot.closePath();
        s.holes.push(slot);
    }
    return new ExtrudeGeometry(s, {depth: 0.019, bevelEnabled: false, curveSegments: 6});
}

/** A wire hanging in even loops between two points. */
export function hangingWire(from: Vector3, to: Vector3, loops: number, sag: number) {
    const points: Vector3[] = [];
    const steps = loops * 8;
    for (let i = 0; i <= steps; i++) {
        const point = from.clone().lerp(to, i / steps);
        point.y -= sag * Math.sin((Math.PI * (i % 8)) / 8);
        points.push(point);
    }
    return new CatmullRomCurve3(points);
}
