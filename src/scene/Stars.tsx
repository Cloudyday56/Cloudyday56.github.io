import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {
    AdditiveBlending,
    BufferGeometry,
    Color,
    Float32BufferAttribute,
    PointsMaterial,
    type Group,
} from "three";
import {dayNight} from "./dayNight";
import {seeded} from "./seeded";
import {glowTexture} from "./textures";

/** Stars all around the room. Each layer twinkles at its own pace. */
const LAYERS = [
    {count: 11000, size: 4, opacity: 0.8, speed: 0.7},
    {count: 1100, size: 7, opacity: 0.95, speed: 1.1},
    {count: 170, size: 15, opacity: 1, speed: 1.6},
];
const TINTS = ["#ffffff", "#fff0cf", "#cfdcff", "#ffd9c2"];

const Stars = () => {
    const group = useRef<Group>(null);

    const layers = useMemo(() => {
        const random = seeded(42);
        const map = glowTexture();
        return LAYERS.map(({count, size}) => {
            const positions: number[] = [];
            const colors: number[] = [];
            for (let i = 0; i < count; i++) {
                const y = random() * 2 - 1;
                const angle = random() * Math.PI * 2;
                const r = Math.sqrt(1 - y * y);
                positions.push(Math.cos(angle) * r * 60, y * 60, Math.sin(angle) * r * 60);
                colors.push(...new Color(TINTS[Math.floor(random() * TINTS.length)]).toArray());
            }
            const geometry = new BufferGeometry();
            geometry.setAttribute("position", new Float32BufferAttribute(positions, 3));
            geometry.setAttribute("color", new Float32BufferAttribute(colors, 3));
            const material = new PointsMaterial({
                size,
                map,
                vertexColors: true,
                sizeAttenuation: false,
                transparent: true,
                depthWrite: false,
                blending: AdditiveBlending,
                toneMapped: false,
            });
            return {geometry, material};
        });
    }, []);

    useFrame(({clock, gl}) => {
        if (!group.current) return;
        group.current.visible = dayNight.mix > 0.01;
        if (!group.current.visible) return;
        layers.forEach(({material}, i) => {
            const {size, opacity, speed} = LAYERS[i];
            material.size = size * gl.getPixelRatio();
            material.opacity = dayNight.mix * opacity * (0.8 + 0.2 * Math.sin(clock.elapsedTime * speed + i * 2));
        });
    });

    return (
        <group ref={group} visible={false}>
            {layers.map(({geometry, material}, i) => <points key={i} geometry={geometry} material={material}/>)}
        </group>
    );
};

export default Stars;
