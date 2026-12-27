import {
    AddEquation,
    AdditiveBlending,
    BufferAttribute,
    BufferGeometry,
    Color,
    CustomBlending,
    DoubleSide,
    Group,
    InstancedBufferAttribute,
    InstancedBufferGeometry,
    Mesh,
    OneFactor,
    OneMinusSrcAlphaFactor,
    ShapeUtils,
    SrcAlphaFactor,
    Vector2,
    ShaderMaterial,
    SRGBColorSpace,
    Vector4,
    ZeroFactor,
    type InterleavedBufferAttribute,
    type Points,
    type Texture,
} from "three";
import {GLTFLoader} from "three/examples/jsm/loaders/GLTFLoader.js";
import {MeshoptDecoder} from "three/examples/jsm/libs/meshopt_decoder.module.js";
import {ROOM, WINDOW} from "./layout";
import {seeded} from "./seeded";

/**
 * The 3D gardens outside the window. art/gardens.py builds them in Blender and works out all their
 * light for day and night; art/pack-gardens.mjs packs them. They are only drawn where the glass is.
 */

const isTouch = window.matchMedia("(pointer: coarse)").matches;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

/** Which gardens there are, in order; the first shows when the page opens. Each is public/garden-<name>.glb. */
export const GARDENS = ["western", "japanese", "mediterranean"];
/** The colour of the open ground far beyond each garden's fence. */
export const FAR_GROUND: Record<string, Color> = {
    western: new Color("#7ea348"),
    japanese: new Color("#729748"),
    mediterranean: new Color("#bcbf78"),
};

/** Brightest stored light by day and night. Must match art/pack-gardens.mjs. */
const BRIGHTEST = {day: 2.6, night: 4};

/** Blades in a tuft of grass, and their colours at the root and the tip. */
const GRASS = {blades: 6, height: 0.085, width: 0.011, root: "#3f661d", tip: "#7fa440"};

/** Soft edges and clear water must not make the page behind the canvas show through. */
const solidEdges = {
    blending: CustomBlending,
    blendEquation: AddEquation,
    blendSrc: OneFactor,
    blendDst: ZeroFactor,
    blendSrcAlpha: ZeroFactor,
    blendDstAlpha: OneFactor,
} as const;
const clear = {...solidEdges, blendSrc: SrcAlphaFactor, blendDst: OneMinusSrcAlphaFactor, depthWrite: false, side: DoubleSide} as const;

/** Shared by the glass and everything behind it. */
export const view = {
    night: {value: 0},
    time: {value: 0},
    ground: {value: new Color()},
    /** From 0 to 1 while one garden sweeps over the last. */
    fade: {value: 0},
};

/** Where on the glass something is, from 0 to 1, and how far the new garden has swept over that spot. */
export const sweep = /* glsl */ `
    uniform float fade;
    float swept(vec2 onGlass) {
        return smoothstep(0.0, 0.22, fade * 1.4 - onGlass.x - (onGlass.y - 0.5) * 0.2);
    }
`;

/** What lies beyond the garden in any direction: open ground that fades into the sky with distance. */
export const sky = /* glsl */ `
    uniform vec3 ground;
    vec3 skyAlong(vec3 ray) {
        vec2 across = ray.yz / max(0.2, -ray.x);
        // The window is mostly looked through from above, so all the colours lie close to the horizon
        float up = smoothstep(-0.34, 0.14, ray.y);

        vec3 day = mix(vec3(0.33, 0.62, 0.92), vec3(0.07, 0.3, 0.78), up);
        // Soft clouds, drifting slowly
        vec2 at = across * vec2(9.0, 4.0) + vec2(0.0, time * 0.012);
        float puff = sin(at.y * 1.3 + sin(at.x * 1.1) * 1.4) * 0.5 + sin(at.x * 1.7 + at.y * 0.8 + 2.0) * 0.35
            + sin(at.y * 3.1 + at.x * 1.9) * 0.18 + sin(at.x * 5.3 - at.y * 4.1) * 0.09;
        day = mix(day, vec3(0.92, 0.95, 0.98), smoothstep(0.4, 1.05, puff) * 0.6);

        vec3 dark = mix(vec3(0.03, 0.035, 0.06), vec3(0.008, 0.012, 0.035), up);
        // Small stars, one in some squares of a grid across the sky
        vec2 grid = across * 80.0;
        vec2 own = fract(sin(vec2(dot(floor(grid), vec2(127.1, 311.7)), dot(floor(grid), vec2(269.5, 183.3)))) * 43758.5);
        float star = smoothstep(0.09, 0.0, length(fract(grid) - 0.2 - own * 0.6)) * step(0.8, fract(own.x * 7.7 + own.y * 3.3));
        dark += vec3(0.75, 0.78, 0.9) * star * (0.35 + own.y * 0.5) * (0.8 + 0.2 * sin(time * 1.3 + own.x * 40.0));
        return mix(day, dark, night);
    }

    vec3 beyond(vec3 ray) {
        vec3 air = skyAlong(ray);
        if (ray.y > -0.01) return air;
        vec3 at = cameraPosition + ray * (cameraPosition.y + 0.05) / -ray.y;
        float far = smoothstep(0.0, 1.0, max((-9.5 - at.x) / 9.5, (-8.5 - at.z) / 11.0));
        // Hazy halfway, or green and blue would mix to a dull grey
        vec3 haze = vec3(0.26, 0.24, 0.16) * far * (1.0 - far) * 1.6 * (1.0 - night);
        return mix(ground * mix(1.0, 0.045, night), air, far) + haze;
    }
`;

const metres = (value: number) => value.toFixed(3);

const throughGlass = /* glsl */ `
    uniform float night, time, arriving;
    uniform vec4 fire;
    varying vec3 vWorld;
    ${sweep}
    ${sky}

    /** Leaves out everything that is not seen through the glass. */
    void throughGlass() {
        float t = (${metres(-ROOM.size / 2 - ROOM.wall + 0.01)} - cameraPosition.x) / (vWorld.x - cameraPosition.x);
        if (t < 0.0 || t > 1.0) discard;
        vec2 at = mix(cameraPosition.zy, vWorld.zy, t);
        vec2 onGlass = vec2(${metres(WINDOW.z + WINDOW.width / 2)} - at.x, at.y - ${metres(WINDOW.bottom)}) / vec2(${metres(WINDOW.width)}, ${metres(WINDOW.top - WINDOW.bottom)});
        if (onGlass.x < 0.0 || onGlass.x > 1.0 || onGlass.y < 0.0 || onGlass.y > 1.0) discard;
        if (fade < 1.0) {
            float grain = fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(0.0671, 0.00584)))) * 0.98 + 0.01;
            if ((swept(onGlass) > grain) != (arriving > 0.5)) discard;
        }
    }

    vec3 lightOf(vec3 day, vec3 dark) {
        // The fire makes its surroundings flicker
        float flicker = sin(time * 9.0) * 0.5 + sin(time * 14.3 + 1.0) * 0.3 + sin(time * 23.7) * 0.2;
        vec3 away = vWorld - fire.xyz;
        dark = dark * dark * ${metres(BRIGHTEST.night)} * (1.0 + flicker * 0.09 * fire.w * exp(-dot(away, away) * 0.6));
        return mix(day * day * ${metres(BRIGHTEST.day)}, dark, night);
    }

    /** The built ground passes into the open ground further out, and trees only a little. Bright spots keep their colour. */
    vec3 finish(vec3 color) {
        float far = smoothstep(0.0, 1.0, max((-7.5 - vWorld.x) / 7.0, (-7.5 - vWorld.z) / 9.5));
        if (far > 0.0) {
            far *= mix(1.0, 0.3, smoothstep(0.0, 0.5, vWorld.y));
            color = mix(color, beyond(normalize(vWorld - cameraPosition)), far);
        }
        float top = max(color.r, max(color.g, color.b));
        if (top < 0.7) return color;
        float held = 0.7 + 0.3 * (top - 0.7) / (top - 0.4);
        // Very bright spots turn a little paler, as they would to the eye
        return mix(color * held / top, vec3(held), 0.35 * (1.0 - 1.0 / (1.0 + 0.4 * (top - 0.7))));
    }
`;

const output = /* glsl */ `
    #include <colorspace_fragment>
`;

const solidShader = {
    vertexShader: /* glsl */ `
        varying vec3 vWorld;
        varying vec2 vUv;
        void main() {
            vUv = uv;
            vec4 world = modelMatrix * vec4(position, 1.0);
            vWorld = world.xyz;
            gl_Position = projectionMatrix * viewMatrix * world;
        }
    `,
    fragmentShader: /* glsl */ `
        uniform sampler2D color, dayLight, nightLight;
        varying vec2 vUv;
        ${throughGlass}
        void main() {
            throughGlass();
            vec3 light = lightOf(texture2D(dayLight, vUv).rgb, texture2D(nightLight, vUv).rgb);
            gl_FragColor = vec4(finish(texture2D(color, vUv).rgb * light), 1.0);
            ${output}
        }
    `,
};

const leafShader = {
    vertexShader: /* glsl */ `
        attribute vec3 place;
        attribute vec4 turn, shape;
        attribute vec3 day, dark;
        uniform float time;
        uniform vec2 sheet;
        varying vec3 vWorld, vDay, vDark;
        varying vec2 vUv;
        varying float vTop;
        void main() {
            float size = shape.x / 255.0;
            vec3 corner = vec3(position.xy * size, 0.0);
            vec4 q = normalize(turn);
            corner += 2.0 * cross(q.xyz, cross(q.xyz, corner) + q.w * corner);
            vec3 world = (modelMatrix * vec4(place, 1.0)).xyz + corner;
            vTop = position.y + 0.5;
            // A light wind: the whole garden leans in slow waves, and each twig stirs on its own
            float wave = sin(time * 0.8 + world.x * 0.9 + world.z * 0.7) + 0.5 * sin(time * 2.1 + place.x * 90.0 + place.z * 70.0);
            world.xz += vec2(0.8, 0.5) * wave * vTop * shape.z / 255.0 * size * 0.045;
            vWorld = world;
            vUv = vec2(mod(shape.y, sheet.x) + position.x + 0.5, floor(shape.y / sheet.x) + 0.5 - position.y) / sheet;
            vDay = day;
            vDark = dark;
            gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        uniform sampler2D leaves;
        varying vec3 vDay, vDark;
        varying vec2 vUv;
        varying float vTop;
        ${throughGlass}
        void main() {
            throughGlass();
            vec4 leaf = texture2D(leaves, vUv);
            // Small pictures lose their thin parts, so from afar everything counts as a little more solid
            vec2 texel = fwidth(vUv) * vec2(textureSize(leaves, 0));
            leaf.a *= 1.0 + max(0.0, log2(max(texel.x, texel.y))) * 0.3;
            float edge = clamp((leaf.a - 0.45) / max(fwidth(leaf.a), 0.001) + 0.5, 0.0, 1.0);
            if (edge < 0.02) discard;
            gl_FragColor = vec4(finish(leaf.rgb * lightOf(vDay, vDark) * mix(0.82, 1.12, vTop)), edge);
            ${output}
        }
    `,
};

const grassShader = {
    vertexShader: /* glsl */ `
        attribute vec3 place;
        attribute vec3 day, dark;
        uniform float time;
        varying vec3 vWorld, vDay, vDark;
        varying float vTop, vTint;
        void main() {
            float own = fract(sin(dot(place.xz, vec2(127.1, 311.7))) * 43758.5);
            float angle = own * 6.283;
            vec3 blade = position;
            blade.xz = mat2(cos(angle), sin(angle), -sin(angle), cos(angle)) * blade.xz;
            blade *= 0.7 + fract(own * 17.0) * 0.6;
            vec3 world = (modelMatrix * vec4(place, 1.0)).xyz + blade;
            vTop = uv.y;
            world.xz += vec2(0.8, 0.5) * (sin(time * 1.1 + world.x * 1.6 + world.z * 1.2) + 0.4 * sin(time * 2.7 + own * 40.0)) * vTop * vTop * 0.008;
            vTint = uv.x * 0.6 + fract(own * 31.0) * 0.4;
            vWorld = world;
            vDay = day;
            vDark = dark;
            gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        uniform vec3 root, tip;
        varying vec3 vDay, vDark;
        varying float vTop, vTint;
        ${throughGlass}
        void main() {
            throughGlass();
            vec3 color = mix(root, tip, vTop * 0.85 + 0.1) * mix(0.8, 1.15, vTint);
            gl_FragColor = vec4(finish(color * lightOf(vDay, vDark)), 1.0);
            ${output}
        }
    `,
};

/** Turns a flat piece to the camera. Flames only turn around their own height. */
const facing = /* glsl */ `
    vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
    vec3 up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
`;

const glowShader = {
    vertexShader: /* glsl */ `
        attribute vec4 glow;
        varying vec3 vWorld;
        varying vec2 vAt;
        varying float vOwn;
        void main() {
            ${facing}
            vAt = position.xy * 2.0;
            vOwn = fract(glow.x * 7.3 + glow.z * 3.1) * 6.283;
            // A little closer than the lamp itself, which would cut it in half
            vec3 towards = normalize(cameraPosition - glow.xyz) * 0.06;
            vWorld = glow.xyz + towards + (right * vAt.x + up * vAt.y) * glow.w;
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        varying vec2 vAt;
        varying float vOwn;
        ${throughGlass}
        void main() {
            throughGlass();
            float reach = max(0.0, 1.0 - length(vAt));
            float shine = reach * reach * 0.5 + pow(reach, 6.0) * 0.5;
            shine *= night * (0.92 + 0.08 * sin(time * 1.7 + vOwn));
            gl_FragColor = vec4(vec3(1.0, 0.62, 0.26) * shine, 1.0);
        }
    `,
};

const fireShader = {
    vertexShader: /* glsl */ `
        uniform vec4 fire;
        varying vec3 vWorld;
        varying vec2 vAt;
        void main() {
            ${facing}
            vAt = vec2(position.x * 2.0, position.y + 0.5);
            vWorld = fire.xyz + (normalize(vec3(right.x, 0.0, right.z)) * position.x + normalize(vec3(0.0, 1.0, 0.0) + up * 0.6) * vAt.y * 1.1) * fire.w;
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        varying vec2 vAt;
        ${throughGlass}
        float tongue(float middle, float height, float wide, float speed) {
            float sway = sin(vAt.y * 7.0 - time * speed + middle * 20.0) * 0.1 * vAt.y;
            float y = vAt.y / (height * (0.88 + 0.12 * sin(time * speed * 0.7 + middle * 9.0)));
            float side = abs(vAt.x - middle - sway) / (wide * sqrt(max(0.0, y + 0.06)) * (1.0 - y) * 2.0 + 0.001);
            return y < 1.0 ? smoothstep(1.0, 0.35, side) * smoothstep(0.0, 0.12, y + 0.02) : 0.0;
        }
        void main() {
            throughGlass();
            float outer = max(max(tongue(0.0, 0.95, 0.42, 7.0), tongue(-0.36, 0.62, 0.3, 8.3)), max(tongue(0.33, 0.7, 0.32, 9.1), tongue(0.13, 0.8, 0.3, 6.1)));
            float inner = max(tongue(0.02, 0.56, 0.26, 7.7), max(tongue(-0.27, 0.36, 0.17, 8.9), tongue(0.27, 0.4, 0.18, 9.7)));
            vec3 color = vec3(0.95, 0.24, 0.03) * outer + vec3(0.5, 0.42, 0.12) * inner;
            gl_FragColor = vec4(color * night, 1.0);
            ${output}
        }
    `,
};

/** Still water seen at a flat angle: ripples, and a mirror of the sky and of what stands behind it. */
const waterShader = {
    vertexShader: /* glsl */ `
        varying vec3 vWorld;
        void main() {
            vWorld = position;
            gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        uniform vec3 deep, mirror;
        uniform vec3 ripple;
        ${throughGlass}
        void main() {
            throughGlass();
            vec2 p = vWorld.xz;
            vec2 lean = vec2(
                sin(p.x * 21.0 + p.y * 9.0 + time * 1.1) + sin(p.x * -13.0 + p.y * 27.0 + time * 1.6) * 0.7,
                sin(p.y * 24.0 - p.x * 7.0 + time * 1.3) + sin(p.y * 15.0 + p.x * 22.0 - time * 0.9) * 0.7
            ) * 0.018;
            // Rings around falling water
            vec2 away = p - ripple.xy;
            float far = length(away);
            lean += away / max(far, 0.01) * sin(far * 75.0 - time * 7.0) * 0.07 * ripple.z * exp(-far * 2.5);
            vec3 ray = normalize(vWorld - cameraPosition);
            vec3 up = normalize(vec3(lean.x, 1.0, lean.y));
            vec3 seen = reflect(ray, up);
            float shine = 0.1 + 0.6 * pow(1.0 - max(0.0, dot(-ray, up)), 2.2);
            vec3 sky = mix(vec3(0.33, 0.6, 0.88), vec3(0.02, 0.03, 0.07), night);
            float uneven = 0.75 + 0.25 * sin(seen.x * 30.0 + seen.z * 24.0);
            vec3 image = mix(mirror * mix(uneven, uneven * 0.12, night), sky, smoothstep(0.34, 0.62, seen.y));
            float glint = pow(max(0.0, dot(seen, normalize(vec3(0.05, 0.5, -0.86)))), 90.0);
            vec3 color = mix(deep * mix(1.0, 0.16, night), image, shine);
            color += mix(vec3(1.0, 0.95, 0.82) * glint * 0.8, vec3(1.0, 0.6, 0.25) * glint * 0.35, night);
            gl_FragColor = vec4(finish(color), mix(0.5, 0.92, shine));
            ${output}
        }
    `,
};

/** Koi swim around the pond just under the surface. */
const koiShader = {
    vertexShader: /* glsl */ `
        attribute vec4 lane;
        uniform vec4 pond;
        uniform float level, time;
        varying vec3 vWorld;
        varying vec2 vAt;
        varying float vOwn;
        vec2 swim(float t) {
            float reach = lane.y * (1.0 + 0.16 * sin(t * 2.0 + lane.w * 6.0));
            return pond.xy + vec2(cos(t), sin(t)) * pond.zw * reach;
        }
        void main() {
            float t = lane.x + time * lane.z;
            vec2 here = swim(t);
            vec2 ahead = normalize(swim(t + 0.05 * sign(lane.z)) - here);
            float size = 0.13 + 0.05 * lane.w;
            float along = position.x;
            // The tail swings more than the head
            float bend = sin(time * 5.0 + lane.w * 40.0 + along * 4.0) * 0.16 * (0.5 - along);
            vec2 at = here + ahead * along * size * 1.9 + vec2(-ahead.y, ahead.x) * (position.y + bend) * size * 0.75;
            vAt = position.xy * 2.0;
            vOwn = lane.w;
            vWorld = vec3(at.x, level - 0.035, at.y);
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        varying vec2 vAt;
        varying float vOwn;
        ${throughGlass}
        void main() {
            throughGlass();
            float x = vAt.x;
            float body = 0.5 * sqrt(max(0.0, 1.0 - pow((x - 0.25) / 0.72, 2.0)));
            float tail = x < -0.35 ? 0.08 + (-0.35 - x) * 0.75 : 0.0;
            float fins = 0.42 * smoothstep(0.16, 0.0, abs(x - 0.38 + abs(vAt.y) * 0.35)) + 0.3;
            float edge = max(max(body, tail), x > 0.1 && x < 0.6 ? fins : 0.0) - abs(vAt.y);
            float cover = smoothstep(0.0, 0.08, edge);
            if (cover < 0.02) discard;
            float patches = sin(x * 7.0 + vOwn * 30.0) + sin(vAt.y * 5.0 + x * 3.0 + vOwn * 50.0);
            vec3 color = mix(vec3(0.95, 0.9, 0.82), vec3(0.93, 0.32, 0.08), smoothstep(-0.2, 0.1, patches + vOwn * 0.8 - 0.2));
            gl_FragColor = vec4(color * mix(0.9, 0.13, night), cover * 0.92);
            ${output}
        }
    `,
};

/** Thin streams of falling water, from their start to where they land. */
const streamShader = {
    vertexShader: /* glsl */ `
        attribute vec4 start, flow;
        varying vec3 vWorld;
        varying vec2 vAt;
        varying float vOwn;
        vec3 fall(float t) {
            return start.xyz + vec3(flow.x * t, -flow.z * t * t, flow.y * t);
        }
        void main() {
            float t = position.y + 0.5;
            vec3 here = fall(t);
            vec3 along = normalize(fall(t + 0.05) - here);
            vec3 side = normalize(cross(along, cameraPosition - here));
            vAt = vec2(position.x * 2.0, t);
            vOwn = fract(start.x * 13.7 + start.z * 7.9);
            vWorld = here + side * position.x * start.w * (1.0 + t * 0.7);
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        varying vec2 vAt;
        varying float vOwn;
        ${throughGlass}
        void main() {
            throughGlass();
            float run = vAt.y * 7.0 - time * 5.0 + vOwn * 20.0;
            float streaks = 0.62 + 0.38 * sin(run * 2.0 + sin(run * 0.7) * 2.0 + vAt.x * 1.5);
            float cover = (1.0 - vAt.x * vAt.x) * streaks * 0.8;
            gl_FragColor = vec4(mix(vec3(0.86, 0.95, 0.97), vec3(0.42, 0.34, 0.24), night), cover);
            ${output}
        }
    `,
};

/** A few leaves or petals sailing down. */
const driftShader = {
    vertexShader: /* glsl */ `
        attribute vec4 own;
        uniform vec3 from, reach;
        uniform float time, landing, size;
        uniform vec2 sheet;
        uniform float cell;
        varying vec3 vWorld;
        varying vec2 vUv;
        void main() {
            float t = fract(own.x + time * mix(0.035, 0.06, own.w));
            float turn = time * mix(0.8, 1.6, own.y) + own.z * 20.0;
            // The last part of the way it lies still, then fades
            float down = min(1.0, t * 1.25);
            float still = 1.0 - smoothstep(0.92, 1.0, down);
            vec3 at = vec3(from.x + (own.y - 0.5) * 2.0 * reach.x, mix(from.y, landing, down), from.z + (own.z - 0.5) * 2.0 * reach.y);
            at.xz += vec2(sin(down * 14.0 + own.w * 9.0), cos(down * 11.0 + own.y * 9.0)) * 0.14 * (1.0 - down) + down * vec2(0.25, 0.15);
            float tip = sin(turn) * 0.9 * still, roll = cos(turn * 0.7) * 0.9 * still;
            vec3 right = normalize(vec3(cos(own.w * 6.3 + turn * 0.3 * still), sin(roll), sin(own.w * 6.3 + turn * 0.3 * still)));
            vec3 ahead = normalize(cross(right, normalize(vec3(sin(tip), 1.0, 0.2 * still))));
            float shown = smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.94, t) * size;
            vWorld = at + (right * position.x + ahead * position.y) * shown;
            vUv = vec2(mod(cell, sheet.x) + position.x + 0.5, floor(cell / sheet.x) + 0.5 - position.y) / sheet;
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
        }
    `,
    fragmentShader: /* glsl */ `
        uniform sampler2D leaves;
        varying vec2 vUv;
        ${throughGlass}
        void main() {
            throughGlass();
            vec4 leaf = texture2D(leaves, vUv);
            if (leaf.a < 0.4) discard;
            gl_FragColor = vec4(finish(leaf.rgb * mix(1.05, 0.13, night)), 1.0);
            ${output}
        }
    `,
};

/** One tuft: bent blades with a tip, drawn at every spot where grass grows. */
function tuft(look: { height: number; width: number }) {
    const random = seeded(4);
    const position: number[] = [], uv: number[] = [];
    for (let i = 0; i < GRASS.blades; i++) {
        const angle = (i + random()) / GRASS.blades * Math.PI * 2;
        const [x, z] = [Math.cos(angle) * 0.03 * random(), Math.sin(angle) * 0.03 * random()];
        const lean = look.height * (0.25 + random() * 0.5);
        const height = look.height * (0.6 + random() * 0.5);
        const tint = random();
        const at = (up: number, side: number) => {
            const out = lean * up * up;
            position.push(
                x + Math.cos(angle) * out - Math.sin(angle) * side * look.width / 2,
                height * up,
                z + Math.sin(angle) * out + Math.cos(angle) * side * look.width / 2,
            );
            uv.push(tint, up);
        };
        const corners = [[0, -1], [0, 1], [0.55, 0.8], [0, -1], [0.55, 0.8], [0.55, -0.8], [0.55, -0.8], [0.55, 0.8], [1, 0]];
        for (const [up, side] of corners) at(up, side);
    }
    const geometry = new InstancedBufferGeometry();
    geometry.setAttribute("position", new BufferAttribute(new Float32Array(position), 3));
    geometry.setAttribute("uv", new BufferAttribute(new Float32Array(uv), 2));
    return geometry;
}

function square() {
    const geometry = new InstancedBufferGeometry();
    geometry.setAttribute("position", new BufferAttribute(new Float32Array([-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0]), 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    return geometry;
}

/** The same square, cut into slices so it can bend along its length. */
function strip(slices: number, along: "x" | "y") {
    const position: number[] = [], index: number[] = [];
    for (let i = 0; i <= slices; i++) {
        const t = i / slices - 0.5;
        position.push(...(along === "y" ? [-0.5, t, 0, 0.5, t, 0] : [t, 0.5, 0, t, -0.5, 0]));
        if (i < slices) index.push(i * 2, i * 2 + 1, i * 2 + 3, i * 2, i * 2 + 3, i * 2 + 2);
    }
    const geometry = new InstancedBufferGeometry();
    geometry.setAttribute("position", new BufferAttribute(new Float32Array(position), 3));
    geometry.setIndex(index);
    return geometry;
}

/** Repeats a shape at every point of the file. */
function repeat(geometry: InstancedBufferGeometry, points: BufferGeometry, names: Record<string, string>) {
    for (const [from, to] of Object.entries(names)) {
        const source = points.getAttribute(from) as BufferAttribute | InterleavedBufferAttribute;
        const {itemSize, normalized} = source;
        // The packed file may pad its values, which leaves gaps between them
        const array = "data" in source ? source.data.array : source.array;
        const stride = "data" in source ? source.data.stride : itemSize;
        const plain = array.slice(0, source.count * itemSize);
        for (let i = 0; i < source.count; i++) for (let c = 0; c < itemSize; c++) plain[i * itemSize + c] = array[i * stride + c];
        geometry.setAttribute(to, new InstancedBufferAttribute(plain, itemSize, normalized));
    }
    geometry.instanceCount = points.getAttribute("position").count;
    return geometry;
}

interface GardenInfo {
    /** x, y, z and radius of each soft light at night. */
    glows: [number, number, number, number][];
    spots: { fire?: [number, number, number, number] };
    /** Water surfaces: their height and outline, colours, number of koi, and where water falls in. */
    waters: { y: number; ring: [number, number][]; deep: string; mirror: string; koi: number; ripple: [number, number] | null }[];
    /** Falling streams: start, sideways reach, drop and width. */
    falls: number[][];
    /** Leaves or petals in the air: their picture, how many, and the space they fall through. */
    drift?: { cell: number; count: number; size: number; at: [number, number, number]; reach: [number, number]; ground: number };
    grass?: { root: string; tip: string; height: number; width: number };
    columns: number;
    rows: number;
}

export interface Garden {
    group: Group;
    /** Glows and flames, which are only drawn at night. */
    lights: Mesh[];
    pictures: Texture[];
    /** 1 for the garden that sweeps in, 0 for the one that leaves. */
    arriving: { value: number };
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

async function build(name: string): Promise<Garden> {
    const {scene, parser} = await loader.loadAsync(`/garden-${name}.glb`);
    const info = scene.userData as GardenInfo;
    const textures = await parser.getDependencies("texture") as Texture[];
    const picture = Object.fromEntries(textures.map((texture) => [texture.name, texture]));
    for (const label of ["color", "leaves"]) {
        picture[label].colorSpace = SRGBColorSpace;
        picture[label].anisotropy = isTouch ? 2 : 8;
    }

    const arriving = {value: 1};
    const shared = {...view, arriving, fire: {value: new Vector4(...(info.spots.fire ?? [0, 0, 0, 0]))}};
    const group = new Group();
    group.name = name;
    const add = (geometry: BufferGeometry, material: ShaderMaterial, order: number) => {
        const mesh = new Mesh(geometry, material);
        // After the glass, which clears the way for it
        mesh.renderOrder = order;
        mesh.frustumCulled = false;
        group.add(mesh);
        return mesh;
    };

    const solid = scene.getObjectByName("hard") as Mesh;
    solid.updateWorldMatrix(true, false);
    add(solid.geometry, new ShaderMaterial({
        ...solidShader,
        uniforms: {...shared, color: {value: picture.color}, dayLight: {value: picture.day}, nightLight: {value: picture.night}},
    }), 2).applyMatrix4(solid.matrixWorld);

    const cards = scene.getObjectByName("cards") as Points;
    cards.updateWorldMatrix(true, false);
    add(repeat(square(), cards.geometry, {position: "place", _turn: "turn", _shape: "shape", _day: "day", _night: "dark"}), new ShaderMaterial({
        ...leafShader,
        side: DoubleSide,
        alphaToCoverage: true,
        ...solidEdges,
        uniforms: {...shared, leaves: {value: picture.leaves}, sheet: {value: [info.columns, info.rows]}},
    }), 3).applyMatrix4(cards.matrixWorld);

    const lawn = scene.getObjectByName("grass") as Points;
    lawn.updateWorldMatrix(true, false);
    const look = {...GRASS, ...info.grass};
    const grass = repeat(tuft(look), lawn.geometry, {position: "place", _day: "day", _night: "dark"});
    if (isTouch) grass.instanceCount = grass.instanceCount >> 1;
    add(grass, new ShaderMaterial({
        ...grassShader,
        side: DoubleSide,
        uniforms: {...shared, root: {value: new Color(look.root)}, tip: {value: new Color(look.tip)}},
    }), 2).applyMatrix4(lawn.matrixWorld);

    const random = seeded(17);
    for (const water of info.waters ?? []) {
        const outline = water.ring.map(([x, z]) => new Vector2(x, z));
        const surface = new BufferGeometry();
        surface.setAttribute("position", new BufferAttribute(new Float32Array(water.ring.flatMap(([x, z]) => [x, water.y, z])), 3));
        surface.setIndex(ShapeUtils.triangulateShape(outline, []).flat());
        if (water.koi) {
            const middle = outline.reduce((sum, at) => sum.add(at), new Vector2()).divideScalar(outline.length);
            const reach = outline.reduce((most, at) => new Vector2(Math.max(most.x, Math.abs(at.x - middle.x)), Math.max(most.y, Math.abs(at.y - middle.y))), new Vector2());
            const koi = strip(8, "x");
            koi.setAttribute("lane", new InstancedBufferAttribute(new Float32Array(Array.from({length: water.koi}, (_, i) => [
                (i / water.koi) * Math.PI * 2 + random(), 0.32 + 0.33 * random(), (0.1 + 0.08 * random()) * (i % 3 === 0 ? -1 : 1), random(),
            ]).flat()), 4));
            koi.instanceCount = water.koi;
            add(koi, new ShaderMaterial({
                ...koiShader, ...clear,
                uniforms: {...shared, pond: {value: new Vector4(middle.x, middle.y, reach.x, reach.y)}, level: {value: water.y}},
            }), 3.2);
        }
        add(surface, new ShaderMaterial({
            ...waterShader, ...clear,
            uniforms: {
                ...shared, deep: {value: new Color(water.deep)}, mirror: {value: new Color(water.mirror)},
                ripple: {value: water.ripple ? [...water.ripple, 1] : [0, 0, 0]},
            },
        }), 3.4);
    }
    if (info.falls?.length) {
        const streams = strip(9, "y");
        streams.setAttribute("start", new InstancedBufferAttribute(new Float32Array(info.falls.flatMap(([x, y, z, , , , width]) => [x, y, z, width])), 4));
        streams.setAttribute("flow", new InstancedBufferAttribute(new Float32Array(info.falls.flatMap(([, , , dx, dz, drop]) => [dx, dz, drop, 0])), 4));
        streams.instanceCount = info.falls.length;
        add(streams, new ShaderMaterial({...streamShader, ...clear, uniforms: shared}), 3.6);
    }
    if (info.drift && !reducedMotion.matches) {
        const {cell, count, size, at, reach, ground} = info.drift;
        const sailing = square();
        sailing.setAttribute("own", new InstancedBufferAttribute(new Float32Array(Array.from({length: count * 4}, random)), 4));
        sailing.instanceCount = count;
        add(sailing, new ShaderMaterial({
            ...driftShader,
            side: DoubleSide,
            uniforms: {
                ...shared, leaves: {value: picture.leaves}, sheet: {value: [info.columns, info.rows]}, cell: {value: cell}, size: {value: size},
                from: {value: at}, reach: {value: [...reach, 0]}, landing: {value: ground},
            },
        }), 3);
    }

    // Not marked as see-through, or they would be drawn after the glass has closed off everything behind it
    const shining = {depthWrite: false, blending: AdditiveBlending, uniforms: shared};
    const glows = square();
    glows.setAttribute("glow", new InstancedBufferAttribute(new Float32Array(info.glows.flat()), 4));
    glows.instanceCount = info.glows.length;
    const lights = [add(glows, new ShaderMaterial({...glowShader, ...shining}), 4)];
    if (info.spots.fire) {
        const flame = square();
        flame.instanceCount = 1;
        lights.push(add(flame, new ShaderMaterial({...fireShader, ...shining}), 4));
    }
    return {group, lights, pictures: textures, arriving};
}

const cache = new Map<string, Promise<Garden>>();

export function loadGarden(name: string) {
    let garden = cache.get(name);
    if (!garden) {
        garden = build(name);
        garden.catch(() => cache.delete(name));
        cache.set(name, garden);
    }
    return garden;
}
