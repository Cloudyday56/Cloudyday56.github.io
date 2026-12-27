import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {SpriteMaterial, type Sprite} from "three";
import {coffeeSound} from "../../audio/effects";
import {Egg} from "../Egg";
import {Model} from "../Model";
import {ignorePointer} from "../pointer";
import {glowTexture} from "../textures";

const PUFFS = 14;
/** Seconds the steam lasts after a click, and how long one puff rises. */
const LASTS = 4.5;
const RISE = 2.6;

export const Mug = ({position}: { position: [number, number, number] }) => {
    const puffs = useRef<(Sprite | null)[]>([]);
    const left = useRef(0);
    const materials = useMemo(() => {
        const map = glowTexture();
        return Array.from({length: PUFFS}, () => new SpriteMaterial({map, transparent: true, opacity: 0, depthWrite: false, color: "#ffffff", toneMapped: false}));
    }, []);

    useFrame(({clock}, delta) => {
        if (left.current <= 0) return;
        left.current -= delta;
        // Eases in and out, so the steam gathers and then thins away.
        const strength = Math.min(1, (LASTS - left.current) / 0.8, Math.max(0, left.current) / 1.8);
        puffs.current.forEach((puff, i) => {
            if (!puff) return;
            const t = (clock.elapsedTime / RISE + i / PUFFS) % 1;
            const sway = Math.sin(clock.elapsedTime * 1.3 + i * 0.9 + t * 5) * 0.03 * t;
            puff.position.set(sway + (i % 3 - 1) * 0.008, 0.1 + t * 0.55, Math.cos(i * 2.1 + t * 4) * 0.022 * t);
            puff.scale.setScalar(0.08 + t * 0.2);
            puff.visible = strength > 0.01;
            materials[i].opacity = strength * Math.sin(Math.PI * t) * 0.8;
        });
    });

    return (
        <group position={position}>
            <Egg
                onActivate={() => {
                    left.current = LASTS;
                    coffeeSound(LASTS);
                }}
                hit={{at: [0, 0.07, 0], radius: 0.1}}
            >
                <Model name="computer" part="mug"/>
            </Egg>
            {materials.map((material, i) => (
                <sprite key={i} ref={(sprite) => void (puffs.current[i] = sprite)} material={material} visible={false}
                        raycast={ignorePointer}/>
            ))}
        </group>
    );
};
