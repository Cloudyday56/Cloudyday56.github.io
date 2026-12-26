import {useRef} from "react";
import {useFrame} from "@react-three/fiber";
import type {Mesh} from "three";
import {Egg} from "../Egg";
import {mat} from "../materials";

const GRAVITY = 5;
const BOUNCE = 0.8;

/** Bounces on the spot when clicked, losing height each time. */
export const Ball = ({position}: { position: [number, number, number] }) => {
    const ball = useRef<Mesh>(null);
    const speed = useRef(0);
    const moving = useRef(false);

    useFrame((_, delta) => {
        if (!ball.current || !moving.current) return;
        const dt = Math.min(delta, 0.033);
        speed.current -= GRAVITY * dt;
        ball.current.position.y += speed.current * dt;
        if (ball.current.position.y > 0) return;
        ball.current.position.y = 0;
        speed.current = Math.abs(speed.current) * BOUNCE;
        if (speed.current < 0.18) moving.current = false;
    });

    return (
        <group position={position}>
            <Egg
                onActivate={() => {
                    speed.current = 2.1;
                    moving.current = true;
                }}
                hit={{at: [0, 0.02, 0], radius: 0.1}}
            >
                <mesh ref={ball} material={mat.cream} castShadow receiveShadow>
                    <sphereGeometry args={[0.036, 24, 18]}/>
                </mesh>
            </Egg>
        </group>
    );
};
