import {useLayoutEffect, useMemo, useRef} from "react";
import {Matrix4, type InstancedMesh} from "three";
import {Box} from "../Box";
import {guitarBody, guitarHead, SOUND_HOLE} from "../geometry";
import {mat} from "../materials";

/** Real classical proportions: 650 mm from the saddle to the nut, neck joined at the 12th fret. */
const SCALE = 0.65;
const SADDLE = 0.175;
const NUT = SADDLE + SCALE;
const FACE = 0.096;
const FINGERBOARD = 0.102;
const FRETS = 18;
const STRINGS = [-0.0215, -0.0129, -0.0043, 0.0043, 0.0129, 0.0215];

const Frets = () => {
    const mesh = useRef<InstancedMesh>(null);
    useLayoutEffect(() => {
        const matrix = new Matrix4();
        for (let i = 0; i < FRETS; i++) {
            mesh.current?.setMatrixAt(i, matrix.makeTranslation(0, NUT - SCALE * (1 - 2 ** (-(i + 1) / 12)), FINGERBOARD + 0.0005));
        }
        if (mesh.current) mesh.current.instanceMatrix.needsUpdate = true;
    }, []);
    return (
        <instancedMesh ref={mesh} args={[undefined, undefined, FRETS]} material={mat.brass} frustumCulled={false}>
            <boxGeometry args={[0.053, 0.0018, 0.0018]}/>
        </instancedMesh>
    );
};

const Head = () => {
    const geometry = useMemo(guitarHead, []);
    return (
        <group position={[0, NUT, 0.08]} rotation-x={-0.22}>
            <mesh geometry={geometry} material={mat.guitarSide} castShadow/>
            {[0.065, 0.1, 0.135].flatMap((y) =>
                [-1, 1].map((side) => (
                    <group key={`${y}${side}`} position={[side * 0.0175, y, 0.009]}>
                        <mesh rotation-z={Math.PI / 2} material={mat.nylon}>
                            <cylinderGeometry args={[0.0042, 0.0042, 0.014, 10]}/>
                        </mesh>
                        <mesh position-x={side * 0.026} rotation-z={Math.PI / 2} material={mat.brass}>
                            <cylinderGeometry args={[0.002, 0.002, 0.02, 8]}/>
                        </mesh>
                        <Box size={[0.012, 0.02, 0.011]} at={[side * 0.038, 0, 0]} material={mat.nylon} radius={0.004}/>
                    </group>
                )),
            )}
        </group>
    );
};

export const Guitar = () => {
    const {body, top, binding} = useMemo(guitarBody, []);

    return (
        <>
            {/* Stand */}
            {[-0.11, 0.11].map((x) => (
                <group key={x}>
                    <Box size={[0.025, 0.03, 0.42]} at={[x, 0.015, 0]} material={mat.darkWood} radius={0.008}/>
                    <Box size={[0.025, 0.1, 0.025]} at={[x, 0.06, 0.18]} material={mat.darkWood} radius={0.008}/>
                    <group position={[x, 0.16, -0.12]} rotation-x={-0.2}>
                        <Box size={[0.025, 0.32, 0.025]} at={[0, 0, 0]} material={mat.darkWood} radius={0.008}/>
                    </group>
                </group>
            ))}
            <Box size={[0.24, 0.025, 0.025]} at={[0, 0.04, 0.02]} material={mat.darkWood} radius={0.008}/>

            <group position={[0, 0.055, 0.03]} rotation-x={-0.17}>
                <mesh geometry={body} material={mat.guitarSide} castShadow receiveShadow/>
                <mesh geometry={top} position-z={0.092} material={mat.guitarTop} receiveShadow/>
                <mesh geometry={binding} position-z={0.0935} material={mat.ebony}/>
                <mesh geometry={binding} material={mat.ebony}/>

                {/* Sound hole and rosette */}
                <group position={[0, SOUND_HOLE.y, 0]}>
                    <mesh position-z={0.0923} material={mat.ebony}>
                        <circleGeometry args={[SOUND_HOLE.radius + 0.002, 40]}/>
                    </mesh>
                    {([[0.047, 0.05, mat.ebony], [0.05, 0.059, mat.rubber], [0.059, 0.062, mat.ebony], [0.0535, 0.0555, mat.nylon]] as const)
                        .map(([inner, outer, material], i) => (
                            <mesh key={i} position-z={FACE + 0.0004 + (i === 3 ? 0.0003 : 0)} material={material}>
                                <ringGeometry args={[inner, outer, 56]}/>
                            </mesh>
                        ))}
                </group>

                {/* Bridge and saddle */}
                <Box size={[0.185, 0.026, 0.008]} at={[0, SADDLE - 0.006, FACE + 0.004]} material={mat.ebony} radius={0.003}/>
                <Box size={[0.056, 0.0035, 0.006]} at={[0, SADDLE, FACE + 0.01]} material={mat.nylon} radius={0.001}/>

                {/* Neck, fingerboard, frets and nut */}
                <Box size={[0.05, 0.37, 0.024]} at={[0, NUT - 0.17, 0.085]} material={mat.guitarSide} radius={0.01}/>
                <Box size={[0.054, NUT - 0.392, 0.006]} at={[0, (NUT + 0.392) / 2, FINGERBOARD - 0.003]} material={mat.ebony} radius={0.001}/>
                <Frets/>
                <Box size={[0.054, 0.006, 0.01]} at={[0, NUT, FINGERBOARD]} material={mat.nylon} radius={0.002}/>
                <Head/>

                {STRINGS.map((x) => (
                    <mesh key={x} position={[x, (SADDLE + NUT) / 2, FINGERBOARD + 0.0055]} material={mat.nylon}>
                        <cylinderGeometry args={[0.0009, 0.0009, SCALE, 5]}/>
                    </mesh>
                ))}
            </group>
        </>
    );
};
