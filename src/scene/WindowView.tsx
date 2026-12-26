import {useEffect, useMemo, useRef} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {ShaderMaterial, Texture} from "three";
import {useStudio} from "../store/studio";
import {dayNight} from "./dayNight";
import {loadYard, YARD, YARD_COUNT, yardProjection, type YardPictures} from "./yard";

/** Seconds to change from one garden to the next. */
const FADE = 1.1;

const vertexShader = /* glsl */ `
    varying vec3 vWorld;
    varying vec2 vUv;
    void main() {
        vUv = uv;
        vec4 world = modelMatrix * vec4(position, 1.0);
        vWorld = world.xyz;
        gl_Position = projectionMatrix * viewMatrix * world;
    }
`;

/**
 * Looks through the glass: follows each line of sight to where it meets the
 * yard's ground, walls or tree, and shows that spot of the rendered picture.
 * The garden keeps its depth while the room turns, at the cost of one flat pane.
 */
const fragmentShader = /* glsl */ `
    uniform sampler2D yardDayA, yardNightA, treeDayA, treeNightA;
    uniform sampler2D yardDayB, yardNightB, treeDayB, treeNightB;
    uniform float night, fade, time;
    uniform vec4 yard;
    uniform mat4 toPicture;
    varying vec3 vWorld;
    varying vec2 vUv;

    vec2 place(vec3 p) {
        vec4 at = toPicture * vec4(p, 1.0);
        return at.xy / at.w * 0.5 + 0.5;
    }

    vec3 garden(sampler2D yardDay, sampler2D yardNight, sampler2D treeDay, sampler2D treeNight, vec2 at, vec2 treeAt) {
        vec3 color = mix(texture2D(yardDay, at).rgb, texture2D(yardNight, at).rgb, night);
        vec4 tree = mix(texture2D(treeDay, treeAt), texture2D(treeNight, treeAt), night);
        return mix(color, tree.rgb, tree.a);
    }

    void main() {
        vec3 ray = normalize(vWorld - cameraPosition);
        // The room is seen from high up. A flatter line of sight shows the garden and not just the grass below.
        ray.y *= 0.45;
        float ground = ray.y < 0.0 ? (yard.x - vWorld.y) / ray.y : 1e5;
        float back = (yard.y - vWorld.x) / min(ray.x, -1e-4);
        float side = (yard.z - vWorld.z) / min(ray.z, -1e-4);
        vec3 hit = vWorld + ray * min(ground, min(back, side));

        // The tree stands on its own upright plane, facing the usual viewpoint.
        float reach = (yard.w - vWorld.x - vWorld.z) / min(ray.x + ray.z, -1e-4);
        vec3 onTree = vWorld + ray * max(reach, 0.0);
        vec2 at = place(hit);
        vec2 treeAt = place(onTree);
        // Leaves stir in a light wind, more so higher up.
        float height = clamp(onTree.y - 0.5, 0.0, 2.0);
        treeAt.x += sin(time * 0.9 + onTree.y * 2.0 + onTree.x * 3.0) * 0.0006 * height;

        vec3 color = garden(yardDayB, yardNightB, treeDayB, treeNightB, at, treeAt);
        if (fade < 1.0) {
            // The new garden sweeps across the glass with a soft, bright edge.
            vec3 before = garden(yardDayA, yardNightA, treeDayA, treeNightA, at, treeAt);
            float shown = smoothstep(0.0, 0.22, fade * 1.4 - vUv.x - (vUv.y - 0.5) * 0.2);
            color = mix(before, color, shown) + vec3(1.0, 0.86, 0.6) * shown * (1.0 - shown) * 0.7;
        }

        // Faint slanted reflections on the glass
        float stripe = fract(vUv.x * 1.3 + vUv.y * 0.55);
        color += smoothstep(0.46, 0.5, stripe) * smoothstep(0.62, 0.58, stripe) * mix(0.035, 0.008, night);

        gl_FragColor = vec4(color, 1.0);
        #include <colorspace_fragment>
    }
`;

const NAMES = ["yardDay", "treeDay", "yardNight", "treeNight"];
const isTouch = window.matchMedia("(pointer: coarse)").matches;

const WindowView = ({width, height}: { width: number; height: number }) => {
    const gl = useThree((s) => s.gl);
    const view = useStudio((s) => s.view % YARD_COUNT);
    const ready = useStudio((s) => s.ready);

    const material = useMemo(() => {
        const uniforms: ShaderMaterial["uniforms"] = {
            night: {value: 0},
            time: {value: 0},
            fade: {value: 0},
            yard: {value: [YARD.ground, YARD.back, YARD.side, YARD.treePlane]},
            toPicture: {value: yardProjection},
        };
        for (const name of NAMES) {
            uniforms[`${name}A`] = {value: new Texture()};
            uniforms[`${name}B`] = {value: new Texture()};
        }
        return new ShaderMaterial({vertexShader, fragmentShader, uniforms});
    }, []);

    // Get the rest once the room is up, so switching is instant. Phones keep them out of graphics memory until needed.
    useEffect(() => {
        if (!ready) return;
        const keep = (pictures: YardPictures) => {
            if (!isTouch) pictures.forEach((picture) => gl.initTexture(picture));
        };
        const timers = Array.from({length: YARD_COUNT * 2}, (_, i) => setTimeout(() => {
            loadYard(i >> 1, i % 2 ? "night" : "day").then(keep, () => {});
        }, 1200 + i * 500));
        return () => timers.forEach(clearTimeout);
    }, [ready, gl]);

    const night = useStudio((s) => s.night);
    const shown = useRef<number | null>(null);
    useEffect(() => {
        let cancelled = false;
        const {uniforms} = material;
        const show = (first: number, pictures: YardPictures) => pictures.forEach((picture, i) => {
            uniforms[`${NAMES[first + i]}B`].value = picture;
        });
        const update = async () => {
            const day = await loadYard(view, "day");
            // Until the night picture is here, the day one stands in for it.
            const dark = night || ready ? await loadYard(view, "night") : day;
            if (cancelled) return;
            if (shown.current !== view) {
                const old = NAMES.map((name) => uniforms[`${name}A`].value as Texture);
                for (const name of NAMES) uniforms[`${name}A`].value = uniforms[`${name}B`].value;
                if (isTouch) old.forEach((picture) => picture.dispose());
                uniforms.fade.value = 0;
                shown.current = view;
            }
            show(0, day);
            show(2, dark);
        };
        update().catch(() => {});
        return () => {
            cancelled = true;
        };
    }, [view, night, ready, material]);

    useFrame(({clock}, delta) => {
        const {night, time, fade} = material.uniforms;
        night.value = dayNight.mix;
        time.value = clock.elapsedTime;
        if (shown.current !== null) fade.value = Math.min(1, fade.value + delta / FADE);
    });

    return (
        <mesh material={material}>
            <planeGeometry args={[width, height]}/>
        </mesh>
    );
};

export default WindowView;
