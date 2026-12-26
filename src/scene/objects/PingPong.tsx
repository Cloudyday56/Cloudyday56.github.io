import {Box} from "../Box";
import {mat} from "../materials";
import {Ball} from "./Ball";

/** Drawn over life size so it reads from the panorama. */
const SCALE = 1.7;

/** A table tennis bat lying flat, with a ball on it that bounces when clicked. The origin is the table top. */
export const PingPong = () => (
    <>
        <group position-y={0.02} rotation-x={-Math.PI / 2} scale={SCALE}>
            {([[0.0045, mat.rubber], [-0.0045, mat.charcoal]] as const).map(([z, material]) => (
                <mesh key={z} position={[0, 0.045, z]} rotation-x={Math.PI / 2} scale={[1, 1, 1.05]} material={material} castShadow receiveShadow>
                    <cylinderGeometry args={[0.075, 0.075, 0.004, 40]}/>
                </mesh>
            ))}
            <mesh position-y={0.045} rotation-x={Math.PI / 2} scale={[1, 1, 1.05]} material={mat.paleWood} castShadow>
                <cylinderGeometry args={[0.0765, 0.0765, 0.0055, 40]}/>
            </mesh>
            <Box size={[0.05, 0.03, 0.0145]} at={[0, -0.025, 0]} material={mat.paleWood} radius={0.005}/>
            <Box size={[0.029, 0.1, 0.023]} at={[0, -0.085, 0]} material={mat.wood} radius={0.009}/>
        </group>
        <Ball position={[0, 0.067, -0.045 * SCALE]}/>
    </>
);
