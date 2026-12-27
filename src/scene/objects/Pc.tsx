import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {
    AdditiveBlending,
    Color,
    DoubleSide,
    MeshBasicMaterial,
    MeshStandardMaterial,
    SpriteMaterial,
    type Group,
} from "three";
import {dayNight} from "../dayNight";
import {pcSound} from "../../audio/effects";
import {Egg} from "../Egg";
import {MergeStatic} from "../MergeStatic";
import {Model} from "../Model";
import {useModel} from "../models";
import {ignorePointer} from "../pointer";
import {glowTexture} from "../textures";

const TABLE = 0.56;
/** Case size: wide, low and deep, with glass on the front and the left side. Matches art/decor.py. */
const [W, H, D] = [0.34, 0.4, 0.44];

const blade = new MeshStandardMaterial({color: "#6d6058", roughness: 0.5, transparent: true, opacity: 0.8, side: DoubleSide});
const glass = new MeshStandardMaterial({
    color: "#bcd3dc", roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.1, depthWrite: false, side: DoubleSide,
});

/** Lighting presets, cycled by clicking the PC. Each gives a colour for a light's position and the time. */
const PRESETS: ((color: Color, at: number, time: number) => void)[] = [
    (color, at, time) => color.setHSL((at * 0.12 + time * 0.08) % 1, 0.85, 0.6),
    (color, at, time) => color.setHSL(0.09, 0.95, 0.56 + 0.1 * Math.sin(time * 1.6 + at)),
    (color, at, time) => color.setHSL(0.54, 0.9, 0.58 + 0.12 * Math.sin(time * 1.6 + at)),
    (color) => color.set("#1d1d22"),
];

interface FanSpec {
    at: [number, number, number];
    turn: [number, number, number];
}

const FANS: FanSpec[] = [
    // A column beside the motherboard, facing the left glass
    ...[0.085, 0.2, 0.315].map((y): FanSpec => ({at: [W / 2 - 0.03, y, 0.145], turn: [0, -Math.PI / 2, 0]})),
    // The floor
    ...[-0.115, 0, 0.115].map((z): FanSpec => ({at: [-0.04, 0.032, z], turn: [-Math.PI / 2, 0, 0]})),
    // The rear exhaust
    {at: [-0.03, 0.3, -D / 2 + 0.03], turn: [0, 0, 0]},
];

const Fan = ({at, turn, ring}: FanSpec & { ring: MeshBasicMaterial }) => {
    const blades = useRef<Group>(null);
    const {geometry} = useModel("pc").get("blades")!;
    useFrame((_, delta) => {
        if (blades.current) blades.current.rotation.z -= delta * 5;
    });
    return (
        <group position={at} rotation={turn}>
            <mesh material={ring}>
                <torusGeometry args={[0.049, 0.0045, 8, 36]}/>
            </mesh>
            <group ref={blades}>
                <mesh geometry={geometry} material={blade}/>
            </group>
        </group>
    );
};

const Case = () => {
    const preset = useRef(0);
    const lights = useMemo(() => Array.from({length: FANS.length + 3}, () => new MeshBasicMaterial({toneMapped: false})), []);
    const halo = useMemo(() => new SpriteMaterial({
        map: glowTexture(), transparent: true, depthWrite: false, blending: AdditiveBlending, opacity: 0,
    }), []);
    const [memory, card, pump] = lights.slice(FANS.length);
    useFrame(({clock}) => {
        lights.forEach((light, i) => PRESETS[preset.current](light.color, i, clock.elapsedTime));
        halo.color.copy(lights[1].color);
        halo.opacity = preset.current === PRESETS.length - 1 ? 0 : 0.1 + 0.28 * dayNight.mix;
    });

    return (
        <Egg
            onActivate={() => {
                preset.current = (preset.current + 1) % PRESETS.length;
                // The last preset is lights off
                pcSound(preset.current < PRESETS.length - 1);
            }}
        >
            <Model name="pc" part="case"/>
            <MergeStatic>
                {[0, 1, 2, 3].map((i) => (
                    <mesh key={i} position={[W / 2 - 0.0565, 0.275, -0.018 + i * 0.013]} material={memory}>
                        <boxGeometry args={[0.005, 0.1, 0.0065]}/>
                    </mesh>
                ))}
            </MergeStatic>
            <mesh position={[W / 2 - 0.151, 0.165, -0.055]} material={card}><boxGeometry args={[0.003, 0.007, 0.22]}/></mesh>
            <mesh position={[W / 2 - 0.076, 0.27, -0.08]} rotation-y={Math.PI / 2} material={pump}>
                <torusGeometry args={[0.026, 0.0035, 8, 32]}/>
            </mesh>
            {FANS.map((fan, i) => <Fan key={i} {...fan} ring={lights[i]}/>)}

            {/* Glass front and left side meet at the corner with no pillar */}
            <mesh position={[0, H / 2, D / 2 - 0.004]} material={glass}><boxGeometry args={[W - 0.004, H - 0.044, 0.005]}/></mesh>
            <mesh position={[-W / 2 + 0.004, H / 2, 0]} material={glass}><boxGeometry args={[0.005, H - 0.044, D - 0.01]}/></mesh>
            <sprite position={[-0.02, H / 2, 0.05]} scale={0.8} material={halo} raycast={ignorePointer}/>
        </Egg>
    );
};

/** A small desk beside the main one, for a glass-cornered PC. */
export const PcTable = () => (
    <>
        <Model name="pc" part="pcTable"/>
        {/* Turned so both glass sides face the open side of the room */}
        <group position={[0, TABLE + 0.017, 0]} rotation-y={Math.PI / 2} scale={1.12}><Case/></group>
    </>
);
