import {useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {MathUtils, type Group} from "three";
import {chairSound} from "../../audio/effects";
import {Egg} from "../Egg";
import {Model} from "../Model";

/** How fast it turns for each radian still to go, and the slowest it creeps before it stops. */
const PACE = 1.7;
const CREEP = 0.12;

/** The seat swivels when clicked: a half, three-quarter or full turn, fast at first and then slowing to a stop. */
export const Chair = () => {
    const seat = useRef<Group>(null);
    const left = useRef(0);
    const speed = useRef(0);

    useFrame(({gl}, delta) => {
        if (!seat.current || !left.current) return;
        const dt = Math.min(delta, 0.033);
        // The speed builds up over a moment, so a click never makes it jerk
        speed.current = MathUtils.damp(speed.current, left.current * PACE + CREEP, 12, dt);
        const step = Math.min(left.current, speed.current * dt);
        seat.current.rotation.y += step;
        left.current -= step;
        if (!left.current) speed.current = 0;
        chairSound(speed.current);
        // Shadows are only drawn when something moves
        gl.shadowMap.needsUpdate = true;
    });

    return (
        <Egg
            onActivate={() => {
                // Another click while it turns adds to the spin
                chairSound(speed.current || CREEP);
                const quarters = 2 + Math.floor(Math.random() * 3);
                left.current = Math.min(left.current + quarters * Math.PI / 2, Math.PI * 6);
            }}
        >
            <Model name="chair" part="legs"/>
            <group ref={seat}><Model name="chair" part="seat"/></group>
        </Egg>
    );
};
