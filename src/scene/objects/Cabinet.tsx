import {Box} from "../Box";
import {mat} from "../materials";
import {Plant} from "./Plants";

const TOP = 0.62;

/** Table tennis bat and ball, drawn over life size so they read from the panorama. */
const PingPong = () => (
    <>
        <group position={[0.08, TOP, 0.02]} rotation={[-0.3, 0.25, 0]} scale={1.7}>
            <group position-y={0.18} rotation-z={0.12}>
                {([[0.0045, mat.rubber], [-0.0045, mat.charcoal]] as const).map(([z, material]) => (
                    <mesh key={z} position-z={z} rotation-x={Math.PI / 2} scale={[1, 1, 1.05]} material={material} castShadow>
                        <cylinderGeometry args={[0.075, 0.075, 0.004, 40]}/>
                    </mesh>
                ))}
                <mesh rotation-x={Math.PI / 2} scale={[1, 1, 1.05]} material={mat.paleWood} castShadow>
                    <cylinderGeometry args={[0.0765, 0.0765, 0.0055, 40]}/>
                </mesh>
                <Box size={[0.05, 0.03, 0.0145]} at={[0, -0.07, 0]} material={mat.paleWood} radius={0.005}/>
                <Box size={[0.029, 0.1, 0.023]} at={[0, -0.13, 0]} material={mat.wood} radius={0.009}/>
            </group>
        </group>
        <mesh position={[0.29, TOP + 0.036, 0.1]} material={mat.cream} castShadow receiveShadow>
            <sphereGeometry args={[0.036, 24, 18]}/>
        </mesh>
    </>
);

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
        <PingPong/>
    </>
);

export const Bin = () => (
    <>
        <mesh position-y={0.15} material={mat.metal} castShadow receiveShadow>
            <cylinderGeometry args={[0.13, 0.1, 0.3, 28, 1, true]}/>
        </mesh>
        {[[0, 0.25, 0.02, 0.065], [0.05, 0.27, -0.04, 0.05]].map(([x, y, z, r]) => (
            <mesh key={x} position={[x, y, z]} material={mat.paper} castShadow>
                <icosahedronGeometry args={[r, 0]}/>
            </mesh>
        ))}
    </>
);
