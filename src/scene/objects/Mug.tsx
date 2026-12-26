import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {SpriteMaterial, type Sprite} from "three";
import {Egg} from "../Egg";
import {mat} from "../materials";
import {MergeStatic} from "../MergeStatic";
import {ignorePointer} from "../pointer";
import {glowTexture} from "../textures";

const PUFFS = 14;
/** Seconds the steam lasts after a click, and how long one puff rises. */
const LASTS = 9;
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
        const strength = Math.min(1, (LASTS - left.current) / 0.8, Math.max(0, left.current) / 2.2);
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
            <Egg onActivate={() => (left.current = LASTS)} hit={{at: [0, 0.07, 0], radius: 0.1}}>
                <MergeStatic>
                    <mesh position-y={0.05} material={mat.mug} castShadow receiveShadow>
                        <cylinderGeometry args={[0.042, 0.038, 0.1, 28]}/>
                    </mesh>
                    <mesh position-y={0.1} rotation-x={Math.PI / 2} material={mat.mug}>
                        <torusGeometry args={[0.0395, 0.0035, 8, 28]}/>
                    </mesh>
                    <mesh position-y={0.1005} rotation-x={-Math.PI / 2} material={mat.coffee}>
                        <circleGeometry args={[0.037, 24]}/>
                    </mesh>
                    <mesh position={[0.047, 0.052, 0]} material={mat.mug} castShadow>
                        <torusGeometry args={[0.026, 0.008, 8, 20]}/>
                    </mesh>
                </MergeStatic>
            </Egg>
            {materials.map((material, i) => (
                <sprite key={i} ref={(sprite) => void (puffs.current[i] = sprite)} material={material} visible={false}
                        raycast={ignorePointer}/>
            ))}
        </group>
    );
};
