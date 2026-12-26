import {useMemo} from "react";
import {useFrame} from "@react-three/fiber";
import {ShaderMaterial, Vector2} from "three";
import {dayNight} from "./dayNight";
import {paint, seeded} from "./textures";

/**
 * The view outside: sky, clouds, mountains and a lakeside with trees and a
 * cabin. The layers shift against each other as the camera moves, so the
 * window looks deep even though it is a single flat plane.
 */
const W = 1536;
const H = 768;

type Ctx = CanvasRenderingContext2D;

function ridge(ctx: Ctx, random: () => number, base: number, height: number, color: string | CanvasGradient) {
    const waves = Array.from({length: 7}, (_, i) => ({f: (i + 1) * 1.7, a: height / (i + 1.4), p: random() * 7}));
    const top = (x: number) => base - waves.reduce((sum, {f, a, p}) => sum + Math.abs(Math.sin((x / W) * f * Math.PI + p)) * a, 0) * 0.6;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 6) ctx.lineTo(x, top(x));
    ctx.lineTo(W, H);
    ctx.fill();
    return top;
}

function vertical(ctx: Ctx, from: number, to: number, colors: string[]) {
    const gradient = ctx.createLinearGradient(0, from, 0, to);
    colors.forEach((color, i) => gradient.addColorStop(i / (colors.length - 1), color));
    return gradient;
}

function skyLayer(night: boolean) {
    return paint(W, H, (ctx) => {
        ctx.fillStyle = vertical(ctx, 0, H * 0.8, night ? ["#0c1238", "#28306b", "#6b5a99"] : ["#5fa9dd", "#a5d5ee", "#fdeccd"]);
        ctx.fillRect(0, 0, W, H);
        const random = seeded(77);
        if (night) {
            // Milky way, then stars and a moon
            ctx.save();
            ctx.translate(W * 0.42, H * 0.3);
            ctx.rotate(-0.35);
            for (let i = 0; i < 260; i++) {
                ctx.fillStyle = `rgba(190, 180, 240, ${0.02 + random() * 0.05})`;
                ctx.beginPath();
                ctx.arc((random() - 0.5) * W * 1.1, (random() + random() - 1) * 90, 10 + random() * 34, 0, 7);
                ctx.fill();
            }
            ctx.restore();
            for (let i = 0; i < 420; i++) {
                ctx.fillStyle = `rgba(255, 246, 222, ${0.35 + random() * 0.65})`;
                ctx.beginPath();
                ctx.arc(random() * W, random() * H * 0.75, 0.6 + random() ** 4 * 3, 0, 7);
                ctx.fill();
            }
        }
        const [x, y, r] = night ? [W * 0.62, H * 0.24, 44] : [W * 0.6, H * 0.27, 40];
        const halo = ctx.createRadialGradient(x, y, r * 0.8, x, y, r * 5);
        halo.addColorStop(0, night ? "rgba(255, 244, 214, 0.45)" : "rgba(255, 246, 214, 0.9)");
        halo.addColorStop(1, "rgba(255, 244, 214, 0)");
        ctx.fillStyle = halo;
        ctx.fillRect(0, 0, W, H);
        ctx.fillStyle = night ? "#fff6dc" : "#fffbe8";
        ctx.beginPath();
        ctx.arc(x, y, r, 0, 7);
        ctx.fill();
        if (night) {
            ctx.fillStyle = "rgba(214, 200, 170, 0.5)";
            for (const [dx, dy, s] of [[-12, -8, 9], [14, 10, 7], [4, -20, 5], [-8, 18, 6]]) {
                ctx.beginPath();
                ctx.arc(x + dx, y + dy, s, 0, 7);
                ctx.fill();
            }
        }
    });
}

/** Tiles sideways, because the clouds drift. */
function cloudLayer() {
    return paint(W, H, (ctx) => {
        const random = seeded(12);
        for (const [cx, cy, size] of [[200, 200, 1.1], [620, 300, 0.8], [900, 170, 1.35], [1300, 270, 1]]) {
            const puffs = Array.from({length: 16}, (_, i) => {
                const t = i / 15 - 0.5;
                return {x: cx + t * 300 * size, r: (24 + (0.25 - t * t) * 190 * (0.7 + random() * 0.5)) * size};
            });
            // Shaded underside first, then the lit tops
            for (const [dy, color] of [[8, "rgba(186, 200, 222, 0.9)"], [0, "#ffffff"], [-7, "#fffdf6"]] as const) {
                ctx.save();
                ctx.beginPath();
                ctx.rect(0, 0, W, cy + 26 * size + dy);
                ctx.clip();
                ctx.fillStyle = color;
                for (const {x, r} of puffs) {
                    for (const wrap of [-W, 0, W]) {
                        ctx.beginPath();
                        ctx.arc(x + wrap, cy + dy + 16 * size - r * 0.45, r * (dy < 0 ? 0.8 : 1), 0, 7);
                        ctx.fill();
                    }
                }
                ctx.restore();
            }
        }
    });
}

function mountainLayer(night: boolean) {
    return paint(W, H, (ctx) => {
        const random = seeded(5);
        const far = ridge(ctx, random, H * 0.72, 150, vertical(ctx, H * 0.35, H * 0.8, night ? ["#4b4d86", "#5b5690"] : ["#8fb0cf", "#c3d6de"]));
        // Snow follows the far ridge line
        ctx.save();
        ctx.globalCompositeOperation = "source-atop";
        ctx.fillStyle = night ? "rgba(186, 190, 235, 0.55)" : "rgba(255, 255, 255, 0.9)";
        ctx.beginPath();
        ctx.moveTo(0, 0);
        for (let x = 0; x <= W; x += 12) {
            const height = Math.max(0, H * 0.6 - far(x));
            ctx.lineTo(x, far(x) + height * 0.3 + (x % 24 ? 14 : -4));
        }
        ctx.lineTo(W, 0);
        ctx.fill();
        ctx.restore();
        ridge(ctx, random, H * 0.76, 90, vertical(ctx, H * 0.5, H * 0.85, night ? ["#333a6c", "#454577"] : ["#6f9a9c", "#a4c2ae"]));
    });
}

function shoreLayer(night: boolean) {
    return paint(W, H, (ctx) => {
        const random = seeded(19);
        const waterline = H * 0.75;
        ridge(ctx, random, waterline - 4, 34, night ? "#26305a" : "#7fa877");
        ctx.fillStyle = vertical(ctx, waterline, H, night ? ["#46508c", "#1d2550"] : ["#bfe3e6", "#5aa6bd"]);
        ctx.fillRect(0, waterline, W, H);
        for (let i = 0; i < 70; i++) {
            const y = waterline + 6 + random() ** 1.5 * (H - waterline);
            ctx.fillStyle = night ? "rgba(255, 240, 205, 0.16)" : "rgba(255, 255, 255, 0.4)";
            ctx.fillRect(random() * W, y, 30 + random() * 90, 2);
        }

        const bank = ridge(ctx, random, H * 0.93, 60, vertical(ctx, H * 0.8, H, night ? ["#1f3a45", "#152a35"] : ["#86b566", "#5f9350"]));

        const pine = (x: number, h: number) => {
            const y = bank(x) + 8;
            ctx.fillStyle = night ? "#152734" : "#6a4a30";
            ctx.fillRect(x - h * 0.03, y - h * 0.14, h * 0.06, h * 0.14);
            for (let i = 0; i < 4; i++) {
                const top = y - h + i * h * 0.19;
                const half = h * (0.1 + i * 0.05);
                ctx.fillStyle = night ? "#1b3a42" : ["#4f8a55", "#467f4e", "#3e7548", "#376b42"][i];
                ctx.beginPath();
                ctx.moveTo(x, top);
                ctx.lineTo(x + half, top + h * 0.32);
                ctx.lineTo(x - half, top + h * 0.32);
                ctx.fill();
            }
        };
        for (let i = 0; i < 30; i++) {
            const x = random() * W;
            // Leave room for the cabin
            if (Math.abs(x - W * 0.44) > 90) pine(x, 70 + random() * 120);
        }

        const cx = W * 0.44;
        const cy = bank(cx) + 10;
        ctx.fillStyle = night ? "#3a2c38" : "#a8683f";
        ctx.fillRect(cx - 50, cy - 56, 100, 56);
        ctx.fillStyle = night ? "#241d2c" : "#7a4330";
        ctx.fillRect(cx + 20, cy - 108, 15, 34);
        ctx.beginPath();
        ctx.moveTo(cx - 64, cy - 54);
        ctx.lineTo(cx, cy - 104);
        ctx.lineTo(cx + 64, cy - 54);
        ctx.fill();
        if (night) {
            const glow = ctx.createRadialGradient(cx, cy - 28, 4, cx, cy - 28, 120);
            glow.addColorStop(0, "rgba(255, 200, 110, 0.5)");
            glow.addColorStop(1, "rgba(255, 200, 110, 0)");
            ctx.fillStyle = glow;
            ctx.fillRect(cx - 120, cy - 148, 240, 240);
        }
        ctx.fillStyle = night ? "#ffd27a" : "#e7f1f1";
        ctx.fillRect(cx - 34, cy - 40, 20, 20);
        ctx.fillRect(cx + 14, cy - 40, 20, 20);
        ctx.fillStyle = night ? "#1c1622" : "#5f3526";
        ctx.fillRect(cx - 8, cy - 36, 16, 36);
    });
}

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

// The back wall faces +z, so the view direction needs no extra rotation.
const fragmentShader = /* glsl */ `
    uniform sampler2D skyDay, skyNight, clouds, mountainsDay, mountainsNight, shoreDay, shoreNight;
    uniform float night, time;
    uniform vec2 size;
    varying vec3 vWorld;
    varying vec2 vUv;

    vec4 over(vec4 below, vec4 above) {
        return vec4(mix(below.rgb, above.rgb, above.a), 1.0);
    }

    void main() {
        vec3 ray = vWorld - cameraPosition;
        vec2 slope = clamp(ray.xy / max(-ray.z, 0.001), vec2(-1.6), vec2(1.6)) * vec2(1.0, 0.22);
        vec2 at = (vUv - 0.5) * size;
        // The pictures are 3 m wide and 1.5 m tall, larger than the window, to leave room to shift.
        vec2 scale = vec2(3.0, 1.5);
        vec2 sky = (at + slope * 0.55) / scale + 0.5;
        vec2 far = (at + slope * 0.4) / scale + 0.5;
        vec2 near = (at + slope * 0.16) / scale + 0.5;

        vec4 color = mix(texture2D(skyDay, sky), texture2D(skyNight, sky), night);
        vec4 cloud = texture2D(clouds, vec2(fract(sky.x + time * 0.004), sky.y));
        cloud.rgb *= mix(vec3(1.0), vec3(0.23, 0.24, 0.45), night);
        cloud.a *= mix(0.95, 0.5, night);
        color = over(color, cloud);
        color = over(color, mix(texture2D(mountainsDay, far), texture2D(mountainsNight, far), night));
        color = over(color, mix(texture2D(shoreDay, near), texture2D(shoreNight, near), night));
        gl_FragColor = color;
        #include <colorspace_fragment>
    }
`;

const WindowView = ({width, height}: { width: number; height: number }) => {
    const material = useMemo(() => new ShaderMaterial({
        vertexShader,
        fragmentShader,
        uniforms: {
            skyDay: {value: skyLayer(false)},
            skyNight: {value: skyLayer(true)},
            clouds: {value: cloudLayer()},
            mountainsDay: {value: mountainLayer(false)},
            mountainsNight: {value: mountainLayer(true)},
            shoreDay: {value: shoreLayer(false)},
            shoreNight: {value: shoreLayer(true)},
            night: {value: 0},
            time: {value: 0},
            size: {value: new Vector2(width, height)},
        },
    }), [width, height]);

    useFrame(({clock}) => {
        material.uniforms.night.value = dayNight.mix;
        material.uniforms.time.value = clock.elapsedTime;
    });

    return (
        <mesh material={material}>
            <planeGeometry args={[width, height]}/>
        </mesh>
    );
};

export default WindowView;
