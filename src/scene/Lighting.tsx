import {useEffect, useRef} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {
    Color,
    MathUtils,
    PMREMGenerator,
    Vector3,
    type DirectionalLight,
    type Group,
    type HemisphereLight,
    type PointLight,
} from "three";
import {RoomEnvironment} from "three/examples/jsm/environments/RoomEnvironment.js";
import {useStudio} from "../store/studio";
import {dayNight} from "./dayNight";
import {LAYOUT} from "./layout";
import {mat} from "./materials";

const DAY = {
    key: new Color("#ffe6bf"),
    sky: new Color("#fff6e4"),
    ground: new Color("#d3a679"),
    keyPosition: new Vector3(5.5, 9, 5),
};
const NIGHT = {
    key: new Color("#93a6dd"),
    sky: new Color("#8f8fb8"),
    ground: new Color("#6b5548"),
    keyPosition: new Vector3(4, 9, 6),
};

const [lampX, , lampZ] = LAYOUT.floorLamp.position;
const [deskX, , deskZ] = LAYOUT.desk.position;

const Lighting = () => {
    const night = useStudio((s) => s.night);
    const gl = useThree((s) => s.gl);
    const scene = useThree((s) => s.scene);
    const key = useRef<DirectionalLight>(null);
    const fill = useRef<HemisphereLight>(null);
    const ceiling = useRef<PointLight>(null);
    const floorLamp = useRef<PointLight>(null);
    const deskLamp = useRef<PointLight>(null);
    const lamps = useRef<Group>(null);
    const camera = useThree((s) => s.camera);
    const ready = useStudio((s) => s.ready);
    /** 0 is full day, 1 is full night, -1 is not set up yet. */
    const mix = useRef(-1);

    // Nothing in the room moves, so shadows are redrawn only when the light changes.
    useEffect(() => {
        gl.shadowMap.autoUpdate = false;
        gl.shadowMap.needsUpdate = true;
        mix.current = -1;
        return () => {
            gl.shadowMap.autoUpdate = true;
        };
    }, [gl]);

    // A soft room reflection gives polished wood, metal and glaze their sheen.
    useEffect(() => {
        const generator = new PMREMGenerator(gl);
        const target = generator.fromScene(new RoomEnvironment(), 0.04);
        scene.environment = target.texture;
        generator.dispose();
        return () => {
            scene.environment = null;
            target.dispose();
        };
    }, [gl, scene]);

    // Lamps cost time on every pixel even when dark, so by day they are switched off completely.
    // Shaders for the lit room are prepared early, so the first switch to night does not stutter.
    useEffect(() => {
        if (!ready) return;
        const timer = setTimeout(() => {
            if (!lamps.current || lamps.current.visible) return;
            lamps.current.visible = true;
            gl.compile(scene, camera);
            lamps.current.visible = false;
        }, 900);
        return () => clearTimeout(timer);
    }, [ready, gl, scene, camera]);

    useFrame((_, delta) => {
        const goal = night ? 1 : 0;
        if (mix.current === goal) return;
        if (!key.current || !fill.current || !ceiling.current || !floorLamp.current || !deskLamp.current) return;

        let t = mix.current < 0 ? goal : MathUtils.damp(mix.current, goal, 3.5, Math.min(delta, 0.1));
        if (Math.abs(t - goal) < 0.002) t = goal;
        mix.current = t;
        dayNight.mix = t;
        if (lamps.current) lamps.current.visible = t > 0;

        key.current.color.lerpColors(DAY.key, NIGHT.key, t);
        key.current.intensity = MathUtils.lerp(2.25, 0.55, t);
        key.current.position.lerpVectors(DAY.keyPosition, NIGHT.keyPosition, t);
        fill.current.color.lerpColors(DAY.sky, NIGHT.sky, t);
        fill.current.groundColor.lerpColors(DAY.ground, NIGHT.ground, t);
        fill.current.intensity = MathUtils.lerp(1.25, 0.5, t);
        scene.environmentIntensity = MathUtils.lerp(0.4, 0.1, t);
        ceiling.current.intensity = 3.6 * t;
        floorLamp.current.intensity = 5.5 * t;
        deskLamp.current.intensity = 1.8 * t;
        mat.lampShade.emissiveIntensity = 0.9 * t;
        mat.bulb.emissiveIntensity = 0.15 + 2.2 * t;
        gl.shadowMap.needsUpdate = true;
    });

    return (
        <>
            <hemisphereLight ref={fill}/>
            <directionalLight
                ref={key}
                castShadow
                shadow-mapSize={[2048, 2048]}
                shadow-camera-left={-4.8}
                shadow-camera-right={4.8}
                shadow-camera-top={4.8}
                shadow-camera-bottom={-4.8}
                shadow-camera-near={1}
                shadow-camera-far={20}
                shadow-bias={-0.0004}
                shadow-normalBias={0.025}
                shadow-radius={5}
            />
            <group ref={lamps} visible={false}>
            {/* Lights the whole room at night, as if from the string lights. */}
            <pointLight ref={ceiling} position={[-0.2, 2.7, 0.2]} color="#ffcf98" distance={12} decay={1.4}/>
            <pointLight ref={floorLamp} position={[lampX - 0.1, 1.5, lampZ + 0.1]} color="#ffb566" distance={6} decay={1.8}/>
            <pointLight ref={deskLamp} position={[deskX - 0.58, 1.12, deskZ + 0.12]} color="#ffc27a" distance={3} decay={1.8}/>
            </group>
        </>
    );
};

export default Lighting;
