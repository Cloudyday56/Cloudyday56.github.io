import {useEffect, useMemo, useRef} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {ShaderMaterial, Vector2} from "three";
import {useStudio} from "../store/studio";
import {dayNight} from "./dayNight";
import {cloudLayer, skyLayer, VIEW_COUNT, viewLayers, type ViewLayers} from "./views";

/** Seconds to change from one view to the next. */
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
 * The layers shift against each other as the camera moves, so the window looks
 * deep even though it is one flat plane. The back wall faces +z, so the view
 * direction needs no extra rotation.
 */
const fragmentShader = /* glsl */ `
    uniform sampler2D skyDay, skyNight, clouds;
    uniform sampler2D farDayA, farNightA, nearDayA, nearNightA;
    uniform sampler2D farDayB, farNightB, nearDayB, nearNightB;
    uniform float night, time, fade;
    uniform vec2 size;
    varying vec3 vWorld;
    varying vec2 vUv;

    float hash(vec2 p) {
        return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
    }

    vec3 over(vec3 below, vec4 above) {
        return mix(below, above.rgb, above.a);
    }

    // Lit windows and lamps flicker very slightly at night.
    vec4 twinkle(vec4 color, vec2 uv) {
        float bright = smoothstep(0.35, 0.9, max(color.r, color.b));
        float beat = sin(time * 1.7 + hash(floor(uv * vec2(190.0, 127.0))) * 40.0);
        color.rgb *= 1.0 + 0.28 * beat * bright * night;
        return color;
    }

    void main() {
        vec3 ray = vWorld - cameraPosition;
        vec2 slope = clamp(ray.xy / max(-ray.z, 0.001), vec2(-1.6), vec2(1.6)) * vec2(1.0, 0.2);
        vec2 at = (vUv - 0.5) * size;
        // The pictures are 5.1 m by 3.4 m, larger than the window, to leave room to shift.
        vec2 scale = vec2(5.1, 3.4);
        vec2 sky = (at + slope * 0.65) / scale + 0.5;
        vec2 far = (at + slope * 0.46) / scale + 0.5;
        vec2 near = (at + slope * 0.16) / scale + 0.5;

        vec3 color = mix(texture2D(skyDay, sky), texture2D(skyNight, sky), night).rgb;
        vec4 cloud = texture2D(clouds, vec2(fract(sky.x + time * 0.003), sky.y));
        cloud.rgb *= mix(vec3(1.0), vec3(0.05, 0.06, 0.14), night);
        cloud.a *= mix(0.95, 0.6, night);
        color = over(color, cloud);

        vec3 a = over(color, twinkle(mix(texture2D(farDayA, far), texture2D(farNightA, far), night), far));
        a = over(a, twinkle(mix(texture2D(nearDayA, near), texture2D(nearNightA, near), night), near));
        vec3 b = over(color, twinkle(mix(texture2D(farDayB, far), texture2D(farNightB, far), night), far));
        b = over(b, twinkle(mix(texture2D(nearDayB, near), texture2D(nearNightB, near), night), near));

        // The new view sweeps across the glass with a soft, bright edge.
        float sweep = fade * 1.4 - vUv.x - (vUv.y - 0.5) * 0.2;
        float shown = smoothstep(0.0, 0.22, sweep);
        color = mix(a, b, shown);
        color += vec3(1.0, 0.86, 0.6) * shown * (1.0 - shown) * 0.7 * step(fade, 0.999);

        // Faint slanted reflections on the glass
        float streak = smoothstep(0.46, 0.5, fract(vUv.x * 1.3 + vUv.y * 0.55)) * smoothstep(0.62, 0.58, fract(vUv.x * 1.3 + vUv.y * 0.55));
        color += streak * mix(0.05, 0.012, night);

        gl_FragColor = vec4(color, 1.0);
        #include <colorspace_fragment>
    }
`;

const WindowView = ({width, height}: { width: number; height: number }) => {
    const gl = useThree((s) => s.gl);
    const view = useStudio((s) => s.view % VIEW_COUNT);
    const ready = useStudio((s) => s.ready);
    const shown = useRef(view);

    const material = useMemo(() => {
        const uniforms: ShaderMaterial["uniforms"] = {
            skyDay: {value: skyLayer(false)},
            skyNight: {value: skyLayer(true)},
            clouds: {value: cloudLayer()},
            night: {value: 0},
            time: {value: 0},
            fade: {value: 1},
            size: {value: new Vector2(width, height)},
        };
        const first = viewLayers(shown.current);
        for (const name of Object.keys(first) as (keyof ViewLayers)[]) {
            uniforms[`${name}A`] = {value: first[name]};
            uniforms[`${name}B`] = {value: first[name]};
        }
        return new ShaderMaterial({vertexShader, fragmentShader, uniforms});
    }, [width, height]);

    // Paint the other views one at a time once the room is up, so switching is instant.
    useEffect(() => {
        if (!ready) return;
        const timers = Array.from({length: VIEW_COUNT}, (_, i) => setTimeout(() => {
            Object.values(viewLayers(i)).forEach((texture) => gl.initTexture(texture));
        }, 2500 + i * 900));
        return () => timers.forEach(clearTimeout);
    }, [ready, gl]);

    useEffect(() => {
        if (shown.current === view) return;
        const next = viewLayers(view);
        for (const name of Object.keys(next) as (keyof ViewLayers)[]) {
            material.uniforms[`${name}A`].value = material.uniforms[`${name}B`].value;
            material.uniforms[`${name}B`].value = next[name];
        }
        material.uniforms.fade.value = 0;
        shown.current = view;
    }, [view, material]);

    useFrame(({clock}, delta) => {
        const {night, time, fade} = material.uniforms;
        night.value = dayNight.mix;
        time.value = clock.elapsedTime;
        fade.value = Math.min(1, fade.value + delta / FADE);
    });

    return (
        <mesh material={material}>
            <planeGeometry args={[width, height]}/>
        </mesh>
    );
};

export default WindowView;
