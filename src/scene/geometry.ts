import {CatmullRomCurve3, Vector3} from "three";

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
