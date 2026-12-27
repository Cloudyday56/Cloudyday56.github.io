import {useRef} from "react";
import {useFrame} from "@react-three/fiber";
import type {Mesh} from "three";
import {grassSound} from "../../audio/effects";
import {Egg} from "../Egg";
import {mat} from "../materials";

const HOP = 0.75;

/** Hops and spins once when clicked. */
export const GrassBlock = ({position}: { position: [number, number, number] }) => {
    const block = useRef<Mesh>(null);
    const time = useRef(HOP);

    useFrame((_, delta) => {
        if (!block.current || time.current >= HOP) return;
        time.current = Math.min(HOP, time.current + delta);
        const t = time.current / HOP;
        block.current.position.y = Math.sin(Math.PI * t) * 0.22;
        block.current.rotation.y = (1 - (1 - t) ** 3) * Math.PI * 2;
    });

    return (
        <group position={position} rotation-y={-0.35}>
            <Egg
                onActivate={() => {
                    if (time.current < HOP) return;
                    time.current = 0;
                    grassSound();
                }}
            >
                <mesh
                    ref={block}
                    material={[mat.grassSide, mat.grassSide, mat.grassTop, mat.grassBottom, mat.grassSide, mat.grassSide]}
                    castShadow
                    receiveShadow
                >
                    <boxGeometry args={[0.2, 0.2, 0.2]}/>
                </mesh>
            </Egg>
        </group>
    );
};
