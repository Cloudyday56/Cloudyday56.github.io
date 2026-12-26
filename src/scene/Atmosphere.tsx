import {useEffect, useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {
    AdditiveBlending,
    BufferGeometry,
    Color,
    Float32BufferAttribute,
    PointsMaterial,
    ShaderMaterial,
    type Group,
    type Mesh,
} from "three";
import {dayNight} from "./dayNight";
import {ROOM, WINDOW} from "./layout";
import {ignorePointer} from "./pointer";
import {glowTexture} from "./textures";
import {seeded} from "./seeded";

const REACH = 2.9;
const SLANT = 0.55;

/** Sunlight, or faint moonlight, falling through the window panes onto the floor. */
const WindowLight = () => {
    const material = useMemo(() => new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        uniforms: {color: {value: new Color()}, strength: {value: 0}},
        vertexShader: /* glsl */ `
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: /* glsl */ `
            uniform vec3 color;
            uniform float strength;
            varying vec2 vUv;
            float band(float x, float a, float b, float soft) {
                return smoothstep(a, a + soft, x) * (1.0 - smoothstep(b - soft, b, x));
            }
            void main() {
                // Edges get softer further from the window.
                float soft = mix(0.012, 0.05, 1.0 - vUv.y);
                float panes = 0.0;
                for (int i = 0; i < 3; i++) panes += band(vUv.x, float(i) / 3.0 + 0.012, float(i + 1) / 3.0 - 0.012, soft);
                float rows = band(vUv.y, 0.0, 0.28, soft) + band(vUv.y, 0.31, 1.0, soft);
                gl_FragColor = vec4(color, panes * rows * strength * mix(0.25, 1.0, vUv.y));
                #include <colorspace_fragment>
            }
        `,
    }), []);

    const geometry = useMemo(() => {
        const near = WINDOW.z + WINDOW.width / 2;
        const far = WINDOW.z - WINDOW.width / 2;
        const wall = -ROOM.size / 2 + 0.02;
        // Just above the rug
        const y = 0.027;
        const g = new BufferGeometry();
        g.setAttribute("position", new Float32BufferAttribute([
            wall, y, near, wall, y, far, wall + REACH, y, near + SLANT, wall + REACH, y, far + SLANT,
        ], 3));
        g.setAttribute("uv", new Float32BufferAttribute([0, 1, 1, 1, 0, 0, 1, 0], 2));
        g.setIndex([0, 2, 1, 1, 2, 3]);
        return g;
    }, []);

    useFrame(() => {
        const t = dayNight.mix;
        material.uniforms.color.value.setRGB(1 - 0.75 * t, 0.78 - 0.4 * t, 0.45 + 0.4 * t);
        material.uniforms.strength.value = 0.3 - 0.2 * t;
    });

    return <mesh geometry={geometry} material={material} raycast={ignorePointer} renderOrder={1}/>;
};

const SPECKS = 70;

/** Dust drifting in the light by the window. */
const Dust = () => {
    const {geometry, material, seeds} = useMemo(() => {
        const random = seeded(91);
        const g = new BufferGeometry();
        g.setAttribute("position", new Float32BufferAttribute(new Float32Array(SPECKS * 3), 3));
        return {
            geometry: g,
            seeds: Array.from({length: SPECKS}, () => [random(), random(), random(), random()]),
            material: new PointsMaterial({
                map: glowTexture(), size: 0.035, color: "#ffeec2", transparent: true, depthWrite: false, blending: AdditiveBlending,
            }),
        };
    }, []);

    useFrame(({clock}) => {
        const time = clock.elapsedTime;
        const position = geometry.getAttribute("position");
        seeds.forEach(([a, b, c, d], i) => position.setXYZ(
            i,
            -ROOM.size / 2 + 0.25 + c * 2 + Math.cos(time * 0.13 + a * 9) * 0.2,
            0.15 + ((b * 2.3 + time * (0.012 + d * 0.02)) % 2.3),
            WINDOW.z + (a - 0.4) * WINDOW.width + Math.sin(time * 0.17 + d * 9) * 0.22,
        ));
        position.needsUpdate = true;
        material.opacity = 0.55 - 0.35 * dayNight.mix;
    });

    return <points geometry={geometry} material={material} raycast={ignorePointer} frustumCulled={false}/>;
};

/** Now and then at night, a shooting star crosses the sky behind the room. */
const ShootingStar = () => {
    const anchor = useRef<Group>(null);
    const streak = useRef<Mesh>(null);
    const flight = useRef({start: 3, x: 0, y: 0, angle: 0});
    const material = useMemo(() => new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        uniforms: {strength: {value: 0}},
        vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
        fragmentShader: /* glsl */ `
            uniform float strength;
            varying vec2 vUv;
            void main() {
                float tail = pow(vUv.x, 3.0) * (1.0 - smoothstep(0.985, 1.0, vUv.x));
                float width = 1.0 - smoothstep(0.0, 0.5 * mix(0.2, 1.0, vUv.x), abs(vUv.y - 0.5));
                gl_FragColor = vec4(1.0, 0.95, 0.85, tail * width * strength);
            }
        `,
    }), []);

    useEffect(() => () => material.dispose(), [material]);

    useFrame(({camera, clock}) => {
        if (!anchor.current || !streak.current) return;
        const f = flight.current;
        const t = (clock.elapsedTime - f.start) / 1.1;
        if (t > 1) {
            f.start = clock.elapsedTime + 4 + Math.random() * 7;
            f.x = (Math.random() - 0.5) * 30;
            f.y = 4 + Math.random() * 8;
            f.angle = -0.35 - Math.random() * 0.35 + (Math.random() < 0.5 ? Math.PI + 0.9 : 0);
        }
        streak.current.visible = t > 0 && t < 1 && dayNight.mix > 0.5;
        if (!streak.current.visible) return;
        // Placed in front of the camera but far behind the room
        anchor.current.position.copy(camera.position);
        anchor.current.quaternion.copy(camera.quaternion);
        streak.current.position.set(f.x + Math.cos(f.angle) * t * 16, f.y + Math.sin(f.angle) * t * 16, -50);
        streak.current.rotation.z = f.angle;
        material.uniforms.strength.value = Math.sin(Math.PI * t) * dayNight.mix;
    });

    return (
        <group ref={anchor}>
            <mesh ref={streak} material={material} visible={false} raycast={ignorePointer} frustumCulled={false}>
                <planeGeometry args={[6, 0.14]}/>
            </mesh>
        </group>
    );
};

const Atmosphere = () => (
    <>
        <WindowLight/>
        <Dust/>
        <ShootingStar/>
    </>
);

export default Atmosphere;
