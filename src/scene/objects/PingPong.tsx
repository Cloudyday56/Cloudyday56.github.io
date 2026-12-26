import {useRef} from "react";
import {useFrame} from "@react-three/fiber";
import type {Group} from "three";
import {Egg} from "../Egg";
import {Model} from "../Model";

const GRAVITY = 5;
const BOUNCE = 0.8;

/** Where the ball rests on the bat. */
const REST: [number, number, number] = [0, 0.071, -0.077];

/**
 * A table tennis bat lying flat with a ball on it. Clicking either one makes the ball bounce
 * on the spot, losing height each time. The origin is the table top.
 */
export const PingPong = () => {
    const ball = useRef<Group>(null);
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
        <Egg
            onActivate={() => {
                speed.current = 2.1;
                moving.current = true;
            }}
            hit={{at: [REST[0], REST[1] + 0.02, REST[2]], radius: 0.1}}
        >
            <Model name="extras" part="bat"/>
            <group position={REST}>
                <group ref={ball}><Model name="extras" part="ball"/></group>
            </group>
        </Egg>
    );
};
