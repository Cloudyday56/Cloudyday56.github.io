import {useLayoutEffect, useMemo, useRef} from "react";
import {Color, Matrix4, Quaternion, Vector3, type InstancedMesh, type MeshStandardMaterial} from "three";
import {projects, type Project} from "../../content/projects";
import {Box} from "../Box";
import {mat} from "../materials";
import {seeded} from "../textures";
import {ProjectBook} from "./Book";
import {Plant} from "./Plants";
import {Speaker} from "./Speaker";

const W = 1.5;
const H = 1.9;
const D = 0.36;
const SHELVES = [0.08, 0.53, 0.98, 1.43];
const SPINES = ["#c4694a", "#46688f", "#7f9c86", "#e3b063", "#8a5a6b", "#f0e2c8", "#5d7f8c", "#b88a5a"];

const FEATURED: Record<Project["id"], { x: number; material: MeshStandardMaterial }> = {
    stockmounts: {x: -0.32, material: mat.bookBlue},
    "gm-platform": {x: 0.3, material: mat.bookRed},
};

/** Plain books that fill the other shelves, drawn as one object. */
const FillerBooks = () => {
    const mesh = useRef<InstancedMesh>(null);
    const books = useMemo(() => {
        const random = seeded(64);
        const result: { matrix: Matrix4; color: Color }[] = [];
        const row = (y: number, from: number, to: number) => {
            let x = from;
            while (x < to) {
                const w = 0.026 + random() * 0.03;
                const h = 0.22 + random() * 0.12;
                const d = 0.19 + random() * 0.05;
                const last = x + w * 2 > to;
                const tilt = new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), last ? 0.16 : 0);
                result.push({
                    matrix: new Matrix4().compose(new Vector3(x + w / 2 - (last ? 0.012 : 0), y + h / 2 + 0.018, 0.02), tilt, new Vector3(w, h, d)),
                    color: new Color(SPINES[Math.floor(random() * SPINES.length)]),
                });
                x += w + 0.002;
            }
        };
        row(SHELVES[1], -0.68, -0.1);
        row(SHELVES[1], 0.32, 0.64);
        row(SHELVES[3], -0.68, -0.32);
        row(SHELVES[3], 0.06, 0.62);
        return result;
    }, []);

    useLayoutEffect(() => {
        const m = mesh.current;
        if (!m) return;
        books.forEach(({matrix, color}, i) => {
            m.setMatrixAt(i, matrix);
            m.setColorAt(i, color);
        });
        m.instanceMatrix.needsUpdate = true;
        if (m.instanceColor) m.instanceColor.needsUpdate = true;
    }, [books]);

    return (
        <instancedMesh ref={mesh} args={[undefined, undefined, books.length]} material={mat.tinted} castShadow receiveShadow
                       frustumCulled={false}>
            <boxGeometry/>
        </instancedMesh>
    );
};

const StorageBox = ({x}: { x: number }) => (
    <group position={[x, SHELVES[0] + 0.018, 0.02]}>
        <Box size={[0.42, 0.27, 0.28]} at={[0, 0.135, 0]} material={mat.wicker} radius={0.02}/>
        <Box size={[0.13, 0.035, 0.012]} at={[0, 0.17, 0.14]} material={mat.darkWood} radius={0.005} cast={false}/>
    </group>
);

export const Bookshelf = () => (
    <>
        {[-1, 1].map((side) => (
            <Box key={side} size={[0.04, H, D]} at={[side * (W / 2 - 0.02), H / 2, 0]} material={mat.wood}/>
        ))}
        <Box size={[W, 0.04, D]} at={[0, H - 0.02, 0]} material={mat.wood}/>
        <Box size={[W - 0.06, H - 0.04, 0.02]} at={[0, H / 2, -D / 2 + 0.02]} material={mat.darkWood} radius={0}/>
        {SHELVES.map((y) => (
            <Box key={y} size={[W - 0.08, 0.035, D - 0.04]} at={[0, y, 0.01]} material={mat.wood} radius={0.008}/>
        ))}

        {projects.map((project) => <ProjectBook key={project.id} project={project} {...FEATURED[project.id]}/>)}
        <FillerBooks/>
        <StorageBox x={-0.46}/>
        <StorageBox x={0}/>
        <StorageBox x={0.46}/>
        <group position={[0.11, SHELVES[1] + 0.018, 0.02]} scale={0.33}><Plant kind="grass"/></group>
        <group position={[-0.14, SHELVES[3] + 0.018, 0.02]} scale={0.34}><Plant kind="broad" pot="pale"/></group>
        <group position={[-0.42, H, 0]} scale={0.5}><Plant kind="trailing"/></group>
        <Speaker position={[0.48, H, 0.02]}/>
    </>
);
