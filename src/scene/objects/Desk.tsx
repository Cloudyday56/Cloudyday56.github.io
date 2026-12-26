import {useLayoutEffect, useRef} from "react";
import {Matrix4, type InstancedMesh} from "three";
import {Box} from "../Box";
import {Interactive} from "../Interactive";
import {mat} from "../materials";

const TOP = 0.75;

const Mug = () => (
    <group position={[0.6, TOP, 0.14]}>
        <mesh position-y={0.05} material={mat.mug} castShadow receiveShadow>
            <cylinderGeometry args={[0.042, 0.038, 0.1, 24]}/>
        </mesh>
        <mesh position-y={0.1005} rotation-x={-Math.PI / 2} material={mat.coffee}>
            <circleGeometry args={[0.035, 24]}/>
        </mesh>
        <mesh position={[0.047, 0.052, 0]} material={mat.mug} castShadow>
            <torusGeometry args={[0.026, 0.008, 8, 20]}/>
        </mesh>
    </group>
);

const GrassBlock = () => (
    <mesh
        position={[0.72, TOP + 0.1, -0.16]}
        rotation-y={-0.35}
        material={[mat.grassSide, mat.grassSide, mat.grassTop, mat.grassBottom, mat.grassSide, mat.grassSide]}
        castShadow
        receiveShadow
    >
        <boxGeometry args={[0.2, 0.2, 0.2]}/>
    </mesh>
);

const KEYS = Array.from({length: 4}, (_, row) =>
    Array.from({length: 13}, (_, i) => new Matrix4().makeTranslation(-0.186 + i * 0.031, 0.021, -0.046 + row * 0.03)),
).flat();

const Keyboard = () => {
    const keys = useRef<InstancedMesh>(null);
    useLayoutEffect(() => {
        KEYS.forEach((matrix, i) => keys.current?.setMatrixAt(i, matrix));
        if (keys.current) keys.current.instanceMatrix.needsUpdate = true;
    }, []);
    return (
        <group position-z={0.27}>
            <Box size={[0.42, 0.018, 0.14]} at={[0, 0.01, 0]} material={mat.wood} radius={0.006}/>
            <instancedMesh ref={keys} args={[undefined, undefined, KEYS.length]} material={mat.cream} receiveShadow frustumCulled={false}>
                <boxGeometry args={[0.027, 0.01, 0.026]}/>
            </instancedMesh>
        </group>
    );
};

const Computer = () => (
    <group position={[0, TOP, -0.12]}>
        <Box size={[0.86, 0.006, 0.34]} at={[0.04, 0.003, 0.26]} material={mat.beanbagSeam} radius={0.002} cast={false}/>
        <Box size={[0.26, 0.015, 0.18]} at={[0, 0.008, 0]} material={mat.metal} radius={0.005}/>
        <Box size={[0.05, 0.16, 0.03]} at={[0, 0.08, -0.03]} material={mat.metal} radius={0.005}/>
        <Box size={[0.7, 0.42, 0.03]} at={[0, 0.32, 0]} material={mat.charcoal} radius={0.012}/>
        <mesh position={[0, 0.32, 0.0162]} material={mat.screen}>
            <planeGeometry args={[0.67, 0.387]}/>
        </mesh>
        <Keyboard/>
        <mesh position={[0.32, 0.014, 0.27]} scale={[0.6, 0.4, 1]} material={mat.cream} castShadow>
            <sphereGeometry args={[0.055, 24, 16]}/>
        </mesh>
    </group>
);

const PenPot = () => (
    <group position={[-0.44, TOP, -0.2]}>
        <mesh position-y={0.05} material={mat.potPale} castShadow receiveShadow>
            <cylinderGeometry args={[0.038, 0.034, 0.1, 24]}/>
        </mesh>
        {([[0.012, 0.15, mat.bookBlue], [-0.014, -0.12, mat.cushion], [0, 0.03, mat.mug]] as const).map(([x, tilt, material]) => (
            <mesh key={x} position={[x, 0.11, x / 2]} rotation-z={-tilt} material={material} castShadow>
                <cylinderGeometry args={[0.005, 0.005, 0.16, 8]}/>
            </mesh>
        ))}
    </group>
);

const Notebook = () => (
    <group position={[-0.62, TOP + 0.009, 0.17]} rotation-y={0.25}>
        <Box size={[0.17, 0.018, 0.23]} at={[0, 0, 0]} material={mat.bookRed} radius={0.004}/>
        <Box size={[0.012, 0.02, 0.232]} at={[0.055, 0, 0]} material={mat.charcoal} radius={0.002} cast={false}/>
    </group>
);

const DeskLamp = () => (
    <group position={[-0.68, TOP, -0.12]}>
        <mesh position-y={0.012} material={mat.metal} castShadow>
            <cylinderGeometry args={[0.075, 0.08, 0.024, 24]}/>
        </mesh>
        <mesh position-y={0.2} material={mat.metal} castShadow>
            <cylinderGeometry args={[0.009, 0.009, 0.38, 10]}/>
        </mesh>
        <mesh position={[0.05, 0.4, 0.04]} rotation-z={0.3} material={mat.lampShade}>
            <coneGeometry args={[0.095, 0.13, 24, 1, true]}/>
        </mesh>
    </group>
);

export const Desk = () => (
    <>
        <Box size={[1.8, 0.045, 0.75]} at={[0, TOP - 0.0225, 0]} material={mat.wood}/>
        {[-0.82, 0.82].flatMap((x) =>
            [-0.3, 0.3].map((z) => (
                <Box key={`${x}${z}`} size={[0.06, TOP - 0.045, 0.06]} at={[x, (TOP - 0.045) / 2, z]}
                     material={mat.darkWood}/>
            )),
        )}
        <Box size={[0.42, 0.34, 0.6]} at={[0.55, 0.53, 0]} material={mat.paleWood}/>
        <Box size={[0.38, 0.145, 0.016]} at={[0.55, 0.62, 0.302]} material={mat.wood} radius={0.006}/>
        <Box size={[0.38, 0.145, 0.016]} at={[0.55, 0.45, 0.302]} material={mat.wood} radius={0.006}/>
        <Box size={[0.1, 0.02, 0.02]} at={[0.55, 0.62, 0.32]} material={mat.brass} radius={0.006}/>
        <Box size={[0.1, 0.02, 0.02]} at={[0.55, 0.45, 0.32]} material={mat.brass} radius={0.006}/>
        <Interactive station="about" marker={[0, TOP + 0.68, -0.1]}><Computer/></Interactive>
        <DeskLamp/>
        <Mug/>
        <GrassBlock/>
        <PenPot/>
        <Notebook/>
    </>
);

export const Chair = () => (
    <>
        <Box size={[0.46, 0.07, 0.44]} at={[0, 0.46, 0]} material={mat.cushion} radius={0.03}/>
        <Box size={[0.42, 0.3, 0.045]} at={[0, 0.78, -0.2]} material={mat.wood} radius={0.02}/>
        {[-0.18, 0.18].map((x) => (
            <group key={x}>
                <Box size={[0.04, 0.44, 0.04]} at={[x, 0.22, 0.17]} material={mat.darkWood} radius={0.01}/>
                <Box size={[0.04, 0.8, 0.04]} at={[x, 0.4, -0.18]} material={mat.darkWood} radius={0.01}/>
            </group>
        ))}
    </>
);
