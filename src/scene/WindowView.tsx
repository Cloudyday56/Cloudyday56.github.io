import {useEffect, useMemo, useRef} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {AdditiveBlending, MeshBasicMaterial, ShaderMaterial} from "three";
import {useStudio} from "../store/studio";
import {dayNight} from "./dayNight";
import {FAR_GROUND, GARDENS, loadGarden, sky, sweep, view as shared, type Garden} from "./garden";
import {ignorePointer} from "./pointer";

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

/** The open ground and the sky, which are drawn before the garden. */
const skyShader = /* glsl */ `
    uniform float night, time;
    varying vec3 vWorld;
    ${sky}
    void main() {
        gl_FragColor = vec4(beyond(normalize(vWorld - cameraPosition)), 1.0);
        #include <colorspace_fragment>
    }
`;

/** In front of the garden: the bright edge of a new one sweeping in, and faint slanted reflections. */
const glassShader = /* glsl */ `
    uniform float night;
    varying vec2 vUv;
    ${sweep}
    void main() {
        float stripe = fract(vUv.x * 1.3 + vUv.y * 0.55);
        vec3 color = vec3(smoothstep(0.46, 0.5, stripe) * smoothstep(0.62, 0.58, stripe) * mix(0.007, 0.004, night));
        float shown = swept(vUv);
        if (fade < 1.0) color += vec3(1.0, 0.86, 0.6) * shown * (1.0 - shown) * 0.7;
        gl_FragColor = vec4(color, 1.0);
        #include <colorspace_fragment>
    }
`;

/** Not seen itself, but hides whatever is drawn later and further away. */
const seal = new MeshBasicMaterial({colorWrite: false});
const isTouch = window.matchMedia("(pointer: coarse)").matches;

/** The glass, and which garden stands behind it. */
const WindowView = ({width, height}: { width: number; height: number }) => {
    const {gl, scene, camera} = useThree();
    const name = useStudio((s) => GARDENS[s.view % GARDENS.length]);
    const ready = useStudio((s) => s.ready);

    // Kept out of the depth, so the garden behind it can be drawn on top
    const skyMaterial = useMemo(() => new ShaderMaterial({vertexShader, fragmentShader: skyShader, uniforms: shared, depthWrite: false}), []);
    const glass = useMemo(() => new ShaderMaterial({
        vertexShader, fragmentShader: glassShader, uniforms: shared, transparent: true, depthWrite: false, blending: AdditiveBlending,
    }), []);
    /** The garden on show, and the one it is replacing. */
    const gardens = useRef<{ now?: Garden; before?: Garden }>({});

    // Get the others once the room is up, so switching is instant. Phones keep them out of graphics memory until needed.
    useEffect(() => {
        if (!ready) return;
        const keep = ({group, pictures}: Garden) => {
            if (isTouch) return;
            pictures.forEach((picture) => gl.initTexture(picture));
            void gl.compileAsync(group, camera, scene);
        };
        const timers = GARDENS.map((other, i) => setTimeout(() => {
            loadGarden(other).then(keep, () => {});
        }, 4000 + i * 1200));
        return () => timers.forEach(clearTimeout);
    }, [ready, gl, scene, camera]);

    useEffect(() => {
        let cancelled = false;
        const change = async () => {
            const garden = await loadGarden(name);
            if (cancelled) return;
            garden.pictures.forEach((picture) => gl.initTexture(picture));
            await gl.compileAsync(garden.group, camera, scene);
            const {now, before} = gardens.current;
            if (cancelled || now === garden) return;
            if (before && before !== garden) scene.remove(before.group);
            if (now) now.arriving.value = 0;
            garden.arriving.value = 1;
            scene.add(garden.group);
            gardens.current = {now: garden, before: now};
            shared.fade.value = 0;
        };
        change().catch(() => {});
        return () => {
            cancelled = true;
        };
    }, [name, gl, scene, camera]);

    useEffect(() => () => {
        const {now, before} = gardens.current;
        for (const garden of [now, before]) if (garden) scene.remove(garden.group);
        gardens.current = {};
    }, [scene]);

    useFrame(({clock}, delta) => {
        const {night, time, fade, ground} = shared;
        const {now, before} = gardens.current;
        night.value = dayNight.mix;
        time.value = clock.elapsedTime;
        if (now) {
            fade.value = Math.min(1, fade.value + delta / FADE);
            ground.value.lerpColors(FAR_GROUND[(before ?? now).group.name], FAR_GROUND[now.group.name], fade.value);
        }
        if (before && fade.value === 1) {
            scene.remove(before.group);
            if (isTouch) before.pictures.forEach((picture) => picture.dispose());
            gardens.current = {now};
        }
        for (const garden of [now, before]) garden?.lights.forEach((light) => (light.visible = dayNight.mix > 0));
    });

    return (
        <>
            {/* Drawn after the room and before the garden */}
            <mesh material={skyMaterial} renderOrder={1}>
                <planeGeometry args={[width, height]}/>
            </mesh>
            {/* Closes off the garden, so nothing flying behind the room shows through the window */}
            <mesh material={seal} renderOrder={5} raycast={ignorePointer}>
                <planeGeometry args={[width, height]}/>
            </mesh>
            <mesh material={glass} position-z={0.002} raycast={ignorePointer}>
                <planeGeometry args={[width, height]}/>
            </mesh>
        </>
    );
};

export default WindowView;
