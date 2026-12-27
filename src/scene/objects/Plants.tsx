import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {MathUtils, Vector3, type Material} from "three";
import {leavesSound} from "../../audio/effects";
import {Egg} from "../Egg";
import {mat} from "../materials";
import {useModel} from "../models";

/** Part names in plants.glb. */
const SPECIES = {tall: "fig", broad: "monstera", grass: "snake", trailing: "pothos"};

interface PlantProps {
    kind: keyof typeof SPECIES;
    pot?: "clay" | "pale";
    /** Replaces the usual leaf material. */
    foliage?: Material;
}

/** About 1.6 m high for "tall" and 1 m for the others at scale 1. */
export const Plant = ({kind, pot = "clay", foliage}: PlantProps) => {
    const parts = useModel("plants");
    const leaves = parts.get(SPECIES[kind])!;

    return (
        <>
            <mesh geometry={parts.get("pot")!.geometry} material={pot === "clay" ? mat.pot : mat.potPale} castShadow receiveShadow/>
            <mesh geometry={parts.get("soil")!.geometry} material={mat.soil} receiveShadow/>
            <mesh geometry={leaves.geometry} material={foliage ?? leaves.material} castShadow receiveShadow/>
        </>
    );
};

/** A plant swings back like a spring: how stiff it is, how soon it settles, and how hard a click pushes. */
const SWAY = {stiffness: 42, damping: 2.4, push: 5.5};

/**
 * A plant that sways when clicked. The leaves bend from the soil up, and the pot stays still.
 * bend is how far; small plants need more of it to be noticed.
 */
export const SwayingPlant = ({kind, pot, bend = 1}: Omit<PlantProps, "foliage"> & { bend?: number }) => {
    const leaves = useModel("plants").get(SPECIES[kind])!;
    /** The bend along x and z, and how much the leaves flutter. */
    const uniforms = useMemo(() => ({sway: {value: new Vector3()}, swayTime: {value: 0}}), []);
    const speed = useRef({x: 0, z: 0});
    const moving = useRef(false);

    const foliage = useMemo(() => {
        const material = leaves.material.clone();
        material.onBeforeCompile = (shader) => {
            Object.assign(shader.uniforms, uniforms);
            shader.vertexShader = "uniform vec3 sway;\nuniform float swayTime;\n" + shader.vertexShader.replace("#include <begin_vertex>", /* glsl */ `
                #include <begin_vertex>
                float lift = max(0.0, position.y - 0.28);
                float far = length(position.xz);
                transformed.xz += sway.xy * 0.1 * pow(lift, 1.3);
                transformed.y += sway.z * 0.02 * far * sin(swayTime * 13.0 + position.x * 9.0 + position.z * 7.0) * min(1.0, lift * 3.0);
            `);
        };
        material.customProgramCacheKey = () => "sway";
        return material;
    }, [leaves, uniforms]);

    useFrame((_, delta) => {
        if (!moving.current) return;
        const dt = Math.min(delta, 0.033);
        const {value: sway} = uniforms.sway;
        const v = speed.current;
        v.x += (-SWAY.stiffness * sway.x - SWAY.damping * v.x) * dt;
        v.z += (-SWAY.stiffness * sway.y - SWAY.damping * v.z) * dt;
        sway.x += v.x * dt;
        sway.y += v.z * dt;
        sway.z = MathUtils.damp(sway.z, 0, 1.6, dt);
        uniforms.swayTime.value += dt;
        if (sway.length() + Math.hypot(v.x, v.z) > 0.01) return;
        sway.set(0, 0, 0);
        moving.current = false;
    });

    return (
        <Egg
            secret
            onActivate={() => {
                const angle = Math.random() * Math.PI * 2;
                // Set, not added, so many quick clicks never throw it about
                const push = SWAY.push * bend;
                speed.current = {x: Math.cos(angle) * push, z: Math.sin(angle) * push};
                uniforms.sway.value.z = bend;
                moving.current = true;
                leavesSound();
            }}
            // Fills the gaps between the leaves
            hit={{at: [0, kind === "tall" ? 1 : 0.65, 0], radius: 0.26}}
        >
            <Plant kind={kind} pot={pot} foliage={foliage}/>
        </Egg>
    );
};
