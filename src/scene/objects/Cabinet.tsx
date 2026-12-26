import {Vector2} from "three";
import {Box} from "../Box";
import {mat} from "../materials";
import {Plant} from "./Plants";

const TOP = 0.62;

export const Cabinet = () => (
    <>
        <Box size={[1, 0.035, 0.42]} at={[0, TOP - 0.0175, 0]} material={mat.wood}/>
        <Box size={[0.96, 0.46, 0.39]} at={[0, 0.355, 0]} material={mat.paleWood}/>
        {[-0.235, 0.235].flatMap((x) =>
            [0.245, 0.465].map((y) => (
                <group key={`${x}${y}`} position={[x, y, 0.197]}>
                    <Box size={[0.45, 0.2, 0.018]} at={[0, 0, 0]} material={mat.wood} radius={0.008}/>
                    <mesh position-z={0.02} material={mat.brass} castShadow>
                        <sphereGeometry args={[0.014, 14, 10]}/>
                    </mesh>
                </group>
            )),
        )}
        {[-0.42, 0.42].flatMap((x) =>
            [-0.14, 0.14].map((z) => (
                <Box key={`${x}${z}`} size={[0.05, 0.14, 0.05]} at={[x, 0.07, z]} material={mat.darkWood}/>
            )),
        )}
        <group position={[-0.32, TOP, 0]} scale={0.42}><Plant kind="broad" pot="pale"/></group>
    </>
);

/** Outline of the can from the middle of its base, up the outside, over the edge and down the inside. */
const CAN = [[0, 0], [0.098, 0], [0.104, 0.008], [0.132, 0.3], [0.124, 0.3], [0.097, 0.016], [0, 0.016]]
    .map(([x, y]) => new Vector2(x, y));

/** Crumpled paper: position, size and turn. */
const PAPERS: [number, number, number, number, number][] = [
    [-0.045, 0.2, 0.035, 0.058, 0.4],
    [0.05, 0.21, 0.03, 0.052, 1.7],
    [0.005, 0.2, -0.055, 0.055, 2.6],
    [0.01, 0.265, 0.005, 0.05, 0.9],
];

export const Bin = () => (
    <>
        <mesh material={mat.metal} castShadow receiveShadow>
            <latheGeometry args={[CAN, 40]}/>
        </mesh>
        <mesh position-y={0.3} rotation-x={Math.PI / 2} material={mat.brass} castShadow>
            <torusGeometry args={[0.128, 0.006, 10, 44]}/>
        </mesh>
        {PAPERS.map(([x, y, z, r, turn]) => (
            <mesh key={turn} position={[x, y, z]} rotation={[turn, turn * 2, 0]} material={mat.crumpled} castShadow receiveShadow>
                <icosahedronGeometry args={[r, 1]}/>
            </mesh>
        ))}
    </>
);
