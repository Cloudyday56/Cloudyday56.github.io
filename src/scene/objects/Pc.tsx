import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {
    AdditiveBlending,
    CatmullRomCurve3,
    Color,
    DoubleSide,
    MeshBasicMaterial,
    MeshStandardMaterial,
    SpriteMaterial,
    TubeGeometry,
    Vector3,
    type Group,
} from "three";
import {Box} from "../Box";
import {dayNight} from "../dayNight";
import {Egg} from "../Egg";
import {mat} from "../materials";
import {MergeStatic} from "../MergeStatic";
import {ignorePointer} from "../pointer";
import {glowTexture} from "../textures";

const TABLE = 0.56;
/** Case size: wide, low and deep, with glass on the front and the left side. */
const [W, H, D] = [0.34, 0.4, 0.44];
const WALL = 0.012;

const black = new MeshStandardMaterial({color: "#17171b", roughness: 0.45, metalness: 0.35});
const board = new MeshStandardMaterial({color: "#24262d", roughness: 0.7});
const silver = new MeshStandardMaterial({color: "#a9adb5", roughness: 0.3, metalness: 0.7});
const blade = new MeshStandardMaterial({color: "#5c616c", roughness: 0.5, transparent: true, opacity: 0.8, side: DoubleSide});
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
    useFrame((_, delta) => {
        if (blades.current) blades.current.rotation.z -= delta * 5;
    });
    return (
        <group position={at} rotation={turn}>
            <mesh material={ring}>
                <torusGeometry args={[0.049, 0.0045, 8, 36]}/>
            </mesh>
            <group ref={blades}>
                <MergeStatic>
                    {Array.from({length: 7}, (_, i) => (
                        <group key={i} rotation-z={(i / 7) * Math.PI * 2}>
                            <mesh position-y={0.028} rotation={[0, 0.6, 0.25]} material={blade}>
                                <planeGeometry args={[0.018, 0.034]}/>
                            </mesh>
                        </group>
                    ))}
                    <mesh rotation-x={Math.PI / 2} material={black}>
                        <cylinderGeometry args={[0.014, 0.014, 0.012, 18]}/>
                    </mesh>
                </MergeStatic>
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
    const tubes = useMemo(() => [0, 0.03].map((shift) => new TubeGeometry(new CatmullRomCurve3([
        new Vector3(W / 2 - 0.075, 0.255 + shift, -0.075),
        new Vector3(W / 2 - 0.14, 0.27 + shift, -0.05),
        new Vector3(W / 2 - 0.13, 0.35, 0.0 + shift),
        new Vector3(W / 2 - 0.1, H - 0.03, 0.03 + shift),
    ]), 24, 0.0065, 8)), []);

    useFrame(({clock}) => {
        lights.forEach((light, i) => PRESETS[preset.current](light.color, i, clock.elapsedTime));
        halo.color.copy(lights[1].color);
        halo.opacity = preset.current === PRESETS.length - 1 ? 0 : 0.1 + 0.28 * dayNight.mix;
    });

    return (
        <Egg onActivate={() => (preset.current = (preset.current + 1) % PRESETS.length)}>
            <MergeStatic>
                {/* Shell: floor, roof, back and right side are solid */}
                <Box size={[W, 0.022, D]} at={[0, 0.011, 0]} material={black} radius={0.005}/>
                <Box size={[W, 0.022, D]} at={[0, H - 0.011, 0]} material={black} radius={0.005}/>
                <Box size={[W, H, WALL]} at={[0, H / 2, -D / 2 + WALL / 2]} material={black} radius={0.003}/>
                <Box size={[WALL, H, D]} at={[W / 2 - WALL / 2, H / 2, 0]} material={black} radius={0.003}/>
                {Array.from({length: 9}, (_, i) => (
                    <Box key={i} size={[W * 0.7, 0.003, 0.012]} at={[0, H + 0.001, -0.14 + i * 0.035]} material={mat.charcoal} radius={0} cast={false}/>
                ))}
                {[-1, 1].flatMap((x) => [-1, 1].map((z) => (
                    <mesh key={`${x}${z}`} position={[x * W * 0.38, -0.008, z * D * 0.38]} material={mat.charcoal}>
                        <cylinderGeometry args={[0.014, 0.012, 0.018, 14]}/>
                    </mesh>
                )))}

                {/* Motherboard on the right side, facing the left glass */}
                <Box size={[0.006, 0.3, 0.24]} at={[W / 2 - 0.02, 0.215, -0.07]} material={board} radius={0}/>
                <Box size={[0.03, 0.09, 0.03]} at={[W / 2 - 0.035, 0.31, -0.155]} material={silver} radius={0.004}/>
                <Box size={[0.022, 0.025, 0.09]} at={[W / 2 - 0.035, 0.345, -0.085]} material={silver} radius={0.004}/>
                <Box size={[0.014, 0.05, 0.06]} at={[W / 2 - 0.03, 0.115, -0.03]} material={silver} radius={0.004}/>
                {/* Cooler, its tubes and the radiator under the roof */}
                <mesh position={[W / 2 - 0.05, 0.27, -0.08]} rotation-z={Math.PI / 2} material={black}>
                    <cylinderGeometry args={[0.034, 0.036, 0.05, 28]}/>
                </mesh>
                {tubes.map((geometry, i) => <mesh key={i} geometry={geometry} material={mat.charcoal}/>)}
                <Box size={[0.13, 0.028, 0.34]} at={[0.05, H - 0.04, 0]} material={board} radius={0.004}/>
                {/* Graphics card */}
                <Box size={[0.13, 0.04, 0.27]} at={[W / 2 - 0.085, 0.165, -0.055]} material={black} radius={0.008}/>
                <Box size={[0.13, 0.006, 0.27]} at={[W / 2 - 0.085, 0.188, -0.055]} material={silver} radius={0.002}/>
                {/* Power button */}
                <mesh position={[W * 0.36, H + 0.002, D * 0.44]} material={silver}>
                    <cylinderGeometry args={[0.008, 0.008, 0.006, 16]}/>
                </mesh>
            </MergeStatic>

            {[0, 1, 2, 3].map((i) => (
                <group key={i} position={[W / 2 - 0.04, 0.275, -0.018 + i * 0.013]}>
                    <mesh material={board}><boxGeometry args={[0.034, 0.1, 0.006]}/></mesh>
                    <mesh position-x={-0.019} material={memory}><boxGeometry args={[0.005, 0.1, 0.0065]}/></mesh>
                </group>
            ))}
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

/** A small desk beside the main one, for a black glass-cornered PC. */
export const PcTable = () => (
    <>
        <Box size={[0.6, 0.035, 0.56]} at={[0, TABLE - 0.0175, 0]} material={mat.wood}/>
        <Box size={[0.52, 0.025, 0.48]} at={[0, 0.2, 0]} material={mat.paleWood}/>
        {[-0.26, 0.26].flatMap((x) => [-0.24, 0.24].map((z) => (
            <Box key={`${x}${z}`} size={[0.045, TABLE - 0.035, 0.045]} at={[x, (TABLE - 0.035) / 2, z]} material={mat.darkWood}/>
        )))}
        {/* Storage box and books on the lower shelf */}
        <Box size={[0.24, 0.13, 0.2]} at={[-0.1, 0.278, 0.02]} material={mat.wicker} radius={0.015}/>
        <Box size={[0.13, 0.05, 0.19]} at={[0.15, 0.238, 0.02]} material={mat.bookBlue} radius={0.006}/>
        <Box size={[0.12, 0.04, 0.17]} at={[0.15, 0.283, 0.02]} material={mat.cushion} radius={0.006}/>
        <group position={[0, TABLE + 0.017, 0.01]} scale={1.12}><Case/></group>
    </>
);
