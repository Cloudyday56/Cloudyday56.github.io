import {useLayoutEffect, useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {Color, Matrix4, type Group, type InstancedMesh} from "three";
import {LIVE} from "../live";
import {mat} from "../materials";

/** Size of one voxel, in metres. */
const V = 0.02;
const COLUMNS = 23;
const ROWS = 17;

/** Position in whole voxels, then colour. */
type Voxel = [x: number, y: number, z: number, color: string];

/** Daily prices, drawn as a wall of green (up) and red (down) bars along the back. */
const PRICES = [4, 5, 4, 5, 6, 7, 6, 5, 6, 8, 9, 8, 9, 11, 10, 11, 12, 11, 13];
/** Coin piles: column, row and number of coins. */
const PILES = [[4, 9, 4], [6, 11, 6], [4, 13, 2], [7, 13.5, 3], [16, 10, 7], [18, 12, 4], [16, 13.5, 5], [18.5, 9, 2]];

function islandVoxels() {
    const voxels: Voxel[] = [];
    const checker = (x: number, z: number, a: string, b: string) => ((x >> 1) + (z >> 1)) % 2 ? a : b;

    for (let x = 0; x < COLUMNS; x++) {
        for (let z = 0; z < ROWS; z++) {
            const edge = x === 0 || z === 0 || x === COLUMNS - 1 || z === ROWS - 1;
            if (edge) {
                const tone = (x + z) % 2 ? "#a9623c" : "#b87048";
                voxels.push([x, 1, z, tone], [x, 2, z, tone]);
                continue;
            }
            const inYard = z >= 8 && z <= 14;
            voxels.push([x, 1, z,
                inYard && x >= 2 && x <= 8 ? checker(x, z, "#7fb4dd", "#93c3e8")
                    : inYard && x >= 14 && x <= 20 ? checker(x, z, "#a78fd0", "#b8a2dc")
                        : checker(x, z, "#ead9ae", "#dcc794")]);
            const nearEdge = x < 3 || z < 3 || x > COLUMNS - 4 || z > ROWS - 4;
            if (nearEdge && x > 1 && z > 1 && x < COLUMNS - 2 && z < ROWS - 2) voxels.push([x, 0, z, "#7a4a30"]);
        }
    }

    PRICES.forEach((price, i) => {
        const color = i && price < PRICES[i - 1] ? "#dd6a62" : "#5cae74";
        for (let y = 0; y < price; y++) voxels.push([i + 2, y + 2, 2, color]);
    });

    // Market stall
    for (const x of [9, 13]) for (const z of [6, 10]) for (let y = 2; y < 7; y++) voxels.push([x, y, z, "#8a5a3a"]);
    for (let x = 10; x < 13; x++) voxels.push([x, 2, 10, "#c08a58"], [x, 3, 10, "#d9b283"]);
    for (let x = 8; x <= 14; x++) {
        for (let z = 5; z <= 11; z++) {
            const rise = z === 5 || z === 11 ? 0 : z === 8 ? 2 : 1;
            voxels.push([x, 7 + rise, z, x % 2 ? "#fbeedb" : "#d9544d"]);
        }
    }

    // Crates, one for each share
    for (const [x, y, z] of [[10, 2, 7], [12, 2, 7], [11, 3, 7], [18, 2, 5], [20, 2, 5], [19, 3, 5], [3, 2, 5]]) {
        voxels.push([x, y, z, "#3f74b5"], [x, y, z + 1, "#4d84c6"]);
    }
    return voxels;
}

/** Half the height and width of the bar in the middle of the coin. */
const BAR = [3, 1];

/** A round coin with a raised rim and a raised, hollow bar on both faces. The bar's lit and shaded sides give it depth. */
function coinVoxels() {
    const voxels: Voxel[] = [];
    for (let x = -6; x <= 6; x++) {
        for (let y = -6; y <= 6; y++) {
            const distance = Math.hypot(x, y);
            if (distance > 6.3) continue;
            const rim = distance > 5.2;
            const [high, wide] = [Math.abs(y), Math.abs(x)];
            const inBar = high <= BAR[0] && wide <= BAR[1];
            const outline = inBar && (high === BAR[0] || wide === BAR[1]);
            voxels.push([x, y, 0, rim ? "#d9971f" : inBar && !outline ? "#c98a1e" : "#f7cc55"]);
            if (rim) voxels.push([x, y, 1, "#e8ab2f"], [x, y, -1, "#e8ab2f"]);
            // Seen from behind, left and right swap.
            if (outline) for (const z of [1, -1]) voxels.push([x, y, z, x * z < 0 || y === BAR[0] ? "#ffe59a" : "#b87514"]);
        }
    }
    return voxels;
}

const Voxels = ({voxels, size, cast = true}: { voxels: Voxel[]; size: number; cast?: boolean }) => {
    const mesh = useRef<InstancedMesh>(null);

    useLayoutEffect(() => {
        const m = mesh.current;
        if (!m) return;
        const matrix = new Matrix4();
        const tone = new Color();
        voxels.forEach(([x, y, z, color], i) => {
            m.setMatrixAt(i, matrix.makeTranslation(x * size, y * size, z * size));
            m.setColorAt(i, tone.set(color));
        });
        m.instanceMatrix.needsUpdate = true;
        if (m.instanceColor) m.instanceColor.needsUpdate = true;
        m.computeBoundingSphere();
    }, [voxels, size]);

    return (
        <instancedMesh ref={mesh} args={[undefined, undefined, voxels.length]} material={mat.tinted} castShadow={cast} receiveShadow>
            {/* A hair smaller than the grid, so every block shows its edges. */}
            <boxGeometry args={[size * 0.95, size * 0.95, size * 0.95]}/>
        </instancedMesh>
    );
};

/** Coinxel as a small model: a market on a voxel island, with a price curve and a turning coin. */
export const CoinIsland = () => {
    const coin = useRef<Group>(null);
    const island = useMemo(islandVoxels, []);
    const coinFace = useMemo(coinVoxels, []);

    useFrame(({clock}) => {
        if (!coin.current) return;
        coin.current.rotation.y = clock.elapsedTime * 0.9;
        coin.current.position.y = 0.34 + Math.sin(clock.elapsedTime * 1.4) * 0.008;
    });

    return (
        <>
            <group position={[-((COLUMNS - 1) / 2) * V, V / 2, -((ROWS - 1) / 2) * V]}>
                <Voxels voxels={island} size={V}/>
                {PILES.flatMap(([x, z, count]) => Array.from({length: count}, (_, i) => (
                    <mesh
                        key={`${x} ${z} ${i}`}
                        position={[x * V + Math.sin(i * 2.4 + x) * 0.002, V * 1.5 + 0.0045 + i * 0.009, z * V + Math.cos(i * 3.1) * 0.002]}
                        material={mat.coin}
                        castShadow
                        receiveShadow
                    >
                        <cylinderGeometry args={[0.018, 0.018, 0.0078, 10]}/>
                    </mesh>
                )))}
            </group>
            <group ref={coin} userData={LIVE} position={[0, 0.34, 0.01]}>
                <Voxels voxels={coinFace} size={0.0088} cast={false}/>
            </group>
        </>
    );
};
