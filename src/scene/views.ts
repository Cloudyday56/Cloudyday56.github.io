import type {CanvasTexture} from "three";
import {paint, seeded} from "./textures";

/**
 * Hand-painted scenery for the window. Every view has a far and a near layer,
 * each for day and night. The sky and clouds are shared.
 */
const W = 1536;
const H = 1024;

type Ctx = CanvasRenderingContext2D;
type Random = () => number;
type Paint = (ctx: Ctx, night: boolean) => void;

const layer = (draw: Paint, night: boolean) => paint(W, H, (ctx) => draw(ctx, night));

function vertical(ctx: Ctx, from: number, to: number, colors: string[]) {
    const gradient = ctx.createLinearGradient(0, from, 0, to);
    colors.forEach((color, i) => gradient.addColorStop(i / (colors.length - 1), color));
    return gradient;
}

function disc(ctx: Ctx, x: number, y: number, r: number, color: string | CanvasGradient) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 7);
    ctx.fill();
}

function halo(ctx: Ctx, x: number, y: number, r: number, rgb: string, strength: number) {
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, r);
    gradient.addColorStop(0, `rgba(${rgb}, ${strength})`);
    gradient.addColorStop(1, `rgba(${rgb}, 0)`);
    ctx.fillStyle = gradient;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
}

function polygon(ctx: Ctx, color: string | CanvasGradient, points: number[][]) {
    ctx.fillStyle = color;
    ctx.beginPath();
    points.forEach(([x, y]) => ctx.lineTo(x, y));
    ctx.fill();
}

function ridge(ctx: Ctx, random: Random, base: number, height: number, color: string | CanvasGradient) {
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

export function skyLayer(night: boolean) {
    return paint(W, H, (ctx) => {
        ctx.fillStyle = vertical(ctx, 0, H * 0.68, night ? ["#03050f", "#0b1130", "#2a2850"] : ["#4f9fd8", "#9fd1ec", "#fdeccd"]);
        ctx.fillRect(0, 0, W, H);
        const random = seeded(77);
        if (night) {
            ctx.save();
            ctx.translate(W * 0.42, H * 0.28);
            ctx.rotate(-0.4);
            for (let i = 0; i < 300; i++) {
                disc(ctx, (random() - 0.5) * W * 1.1, (random() + random() - 1) * 110, 12 + random() * 40, `rgba(150, 146, 220, ${0.012 + random() * 0.035})`);
            }
            ctx.restore();
            for (let i = 0; i < 560; i++) {
                disc(ctx, random() * W, random() * H * 0.62, 0.6 + random() ** 4 * 3, `rgba(255, 246, 222, ${0.25 + random() * 0.7})`);
            }
        }
        const [x, y, r] = night ? [W * 0.6, H * 0.24, 46] : [W * 0.6, H * 0.25, 44];
        halo(ctx, x, y, r * 5, "255, 244, 214", night ? 0.3 : 0.9);
        disc(ctx, x, y, r, night ? "#fff3d4" : "#fffbe8");
        if (night) for (const [dx, dy, s] of [[-14, -9, 10], [16, 11, 8], [5, -23, 6], [-9, 20, 7]]) disc(ctx, x + dx, y + dy, s, "rgba(206, 190, 160, 0.5)");
    });
}

/** Tiles sideways, because the clouds drift. */
export function cloudLayer() {
    return paint(W, H, (ctx) => {
        const random = seeded(12);
        for (const [cx, cy, size] of [[180, 300, 1.1], [620, 400, 0.8], [900, 210, 1.35], [1300, 350, 1]]) {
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
                for (const {x, r} of puffs) {
                    for (const wrap of [-W, 0, W]) disc(ctx, x + wrap, cy + dy + 16 * size - r * 0.45, r * (dy < 0 ? 0.8 : 1), color);
                }
                ctx.restore();
            }
        }
    });
}

function water(ctx: Ctx, random: Random, top: number, night: boolean) {
    ctx.fillStyle = vertical(ctx, top, H, night ? ["#1d2750", "#070b1e"] : ["#bfe3e6", "#4b9ab6"]);
    ctx.fillRect(0, top, W, H - top);
    for (let i = 0; i < 110; i++) {
        const y = top + 5 + random() ** 1.6 * (H - top);
        ctx.fillStyle = night ? "rgba(255, 236, 196, 0.12)" : "rgba(255, 255, 255, 0.38)";
        ctx.fillRect(random() * W, y, 30 + random() * 100, 2);
    }
}

function pine(ctx: Ctx, x: number, y: number, h: number, night: boolean) {
    ctx.fillStyle = night ? "#0a141d" : "#6a4a30";
    ctx.fillRect(x - h * 0.03, y - h * 0.14, h * 0.06, h * 0.14);
    for (let i = 0; i < 4; i++) {
        const top = y - h + i * h * 0.19;
        const half = h * (0.1 + i * 0.05);
        polygon(ctx, night ? ["#12262d", "#10222a", "#0e1e26", "#0c1a22"][i] : ["#4f8a55", "#467f4e", "#3e7548", "#376b42"][i],
            [[x, top], [x + half, top + h * 0.32], [x - half, top + h * 0.32]]);
    }
}

// ---------------------------------------------------------------- Mountain lake

const lakeFar: Paint = (ctx, night) => {
    const random = seeded(5);
    const far = ridge(ctx, random, H * 0.6, 210, vertical(ctx, H * 0.25, H * 0.66, night ? ["#23284f", "#2d2f58"] : ["#84a8ca", "#c3d6de"]));
    // Snow follows the far ridge line
    ctx.save();
    ctx.globalCompositeOperation = "source-atop";
    ctx.fillStyle = night ? "rgba(130, 138, 196, 0.5)" : "rgba(255, 255, 255, 0.92)";
    ctx.beginPath();
    ctx.moveTo(0, 0);
    for (let x = 0; x <= W; x += 12) ctx.lineTo(x, far(x) + Math.max(0, H * 0.48 - far(x)) * 0.35 + (x % 24 ? 16 : -4));
    ctx.lineTo(W, 0);
    ctx.fill();
    ctx.restore();
    ridge(ctx, random, H * 0.63, 110, vertical(ctx, H * 0.4, H * 0.7, night ? ["#171c3c", "#1f2446"] : ["#6f9a9c", "#a4c2ae"]));
};

const lakeNear: Paint = (ctx, night) => {
    const random = seeded(19);
    const shore = H * 0.6;
    ridge(ctx, random, shore - 2, 40, night ? "#111833" : "#7fa877");
    water(ctx, random, shore, night);
    if (night) for (let i = 0; i < 26; i++) {
        ctx.fillStyle = `rgba(255, 240, 200, ${0.34 - i * 0.011})`;
        const w = 60 + random() * 70;
        ctx.fillRect(W * 0.6 - w / 2 + (random() - 0.5) * 30, shore + 8 + i * 9, w, 3);
    }

    // A jetty and a rowing boat
    ctx.fillStyle = night ? "#1a1820" : "#8d6240";
    ctx.fillRect(W * 0.52, H * 0.752, 190, 9);
    for (let i = 0; i < 5; i++) ctx.fillRect(W * 0.52 + 10 + i * 42, H * 0.752, 7, 40);
    polygon(ctx, night ? "#2a2028" : "#c4573f", [[W * 0.67, H * 0.75], [W * 0.67 + 96, H * 0.75], [W * 0.67 + 78, H * 0.776], [W * 0.67 + 16, H * 0.776]]);

    const bank = ridge(ctx, random, H * 0.86, 80, vertical(ctx, H * 0.74, H, night ? ["#10242a", "#081419"] : ["#8cbb6a", "#528544"]));
    for (let i = 0; i < 34; i++) {
        const x = random() * W;
        // Leave room for the cabin and the view over the water
        const open = Math.abs(x - W * 0.4) < 100 || (x > W * 0.48 && x < W * 0.72);
        pine(ctx, x, bank(x) + 8, open ? 26 + random() * 26 : 110 + random() * 190, night);
    }

    const cx = W * 0.4;
    const cy = bank(cx) + 12;
    ctx.fillStyle = night ? "#241a22" : "#a8683f";
    ctx.fillRect(cx - 60, cy - 66, 120, 66);
    ctx.fillStyle = night ? "rgba(0, 0, 0, 0.3)" : "rgba(90, 48, 24, 0.35)";
    for (let i = 1; i < 6; i++) ctx.fillRect(cx - 60, cy - 66 + i * 11, 120, 2);
    ctx.fillStyle = night ? "#15111a" : "#7a4330";
    ctx.fillRect(cx + 26, cy - 126, 18, 40);
    polygon(ctx, night ? "#15111a" : "#7a4330", [[cx - 76, cy - 64], [cx, cy - 122], [cx + 76, cy - 64]]);
    if (night) halo(ctx, cx, cy - 34, 150, "255, 190, 96", 0.45);
    ctx.fillStyle = night ? "#ffd27a" : "#e7f1f1";
    ctx.fillRect(cx - 42, cy - 48, 24, 24);
    ctx.fillRect(cx + 18, cy - 48, 24, 24);
    ctx.fillStyle = night ? "#0f0c14" : "#5f3526";
    ctx.fillRect(cx - 10, cy - 44, 20, 44);

    if (!night) {
        for (let i = 0; i < 260; i++) {
            const x = random() * W;
            disc(ctx, x, bank(x) + 24 + random() * 130, 2 + random() * 3, ["#fff3d6", "#f2b84f", "#e2765a", "#c58bd0"][Math.floor(random() * 4)]);
        }
    }
};

// ---------------------------------------------------------------- City helpers

interface Tower {
    x: number;
    base: number;
    w: number;
    h: number;
    day: [string, string];
    night: string;
    /** Window size in pixels. */
    pane?: number;
    lit?: number;
}

const LAMPS = ["#ffd98a", "#ffc56b", "#fff0c9", "#a9d4ff"];

function tower(ctx: Ctx, random: Random, night: boolean, {x, base, w, h, day, night: dark, pane = 7, lit = 0.42}: Tower) {
    const left = x - w / 2;
    const top = base - h;
    const side = ctx.createLinearGradient(left, 0, left + w, 0);
    side.addColorStop(0, night ? dark : day[0]);
    side.addColorStop(0.68, night ? dark : day[0]);
    side.addColorStop(0.7, night ? "#05070f" : day[1]);
    side.addColorStop(1, night ? "#05070f" : day[1]);
    ctx.fillStyle = side;
    ctx.fillRect(left, top, w, h);
    const step = pane * 1.75;
    for (let y = top + step; y < base - pane; y += step) {
        for (let wx = left + pane * 0.7; wx < left + w - pane; wx += step) {
            if (night) {
                if (random() > lit) continue;
                ctx.globalAlpha = 0.45 + random() * 0.55;
                ctx.fillStyle = LAMPS[Math.floor(random() ** 1.6 * LAMPS.length)];
            } else {
                ctx.globalAlpha = 0.3 + random() * 0.35;
                ctx.fillStyle = random() > 0.8 ? "#ffffff" : "#d9eef7";
            }
            ctx.fillRect(wx, y, pane, pane * 1.05);
        }
    }
    ctx.globalAlpha = 1;
    return {left, top};
}

const GLASS: [string, string][] = [["#8fb4c8", "#6d94ab"], ["#b9a48e", "#98836f"], ["#a5b8b4", "#82978f"], ["#c9b7a4", "#a59280"], ["#7f9fbb", "#61819d"]];

// ---------------------------------------------------------------- Montreal

const montrealFar: Paint = (ctx, night) => {
    const random = seeded(8);
    // Mount Royal and its cross
    const hill = (x: number) => H * 0.52 - 190 * Math.exp(-(((x - W * 0.36) / 330) ** 2)) - 70 * Math.exp(-(((x - W * 0.62) / 260) ** 2));
    ctx.fillStyle = vertical(ctx, H * 0.3, H * 0.6, night ? ["#101b2b", "#0d1524"] : ["#6d9a68", "#8fb585"]);
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 6) ctx.lineTo(x, hill(x) - Math.abs(Math.sin(x * 0.11)) * 5);
    ctx.lineTo(W, H);
    ctx.fill();
    for (let i = 0; i < 420; i++) {
        const x = random() * W;
        disc(ctx, x, hill(x) + 8 + random() * 110, 6 + random() * 9, night ? `rgba(8, 18, 26, ${random() * 0.6})` : ["rgba(82, 128, 74, 0.5)", "rgba(126, 164, 96, 0.5)", "rgba(206, 140, 70, 0.35)"][Math.floor(random() * 3)]);
    }
    const [cx, cy] = [W * 0.36, hill(W * 0.36)];
    if (night) halo(ctx, cx, cy - 34, 70, "255, 246, 220", 0.6);
    ctx.fillStyle = night ? "#fffbe9" : "#6f7680";
    ctx.fillRect(cx - 3, cy - 62, 6, 62);
    ctx.fillRect(cx - 18, cy - 46, 36, 6);

    const base = H * 0.66;
    for (let i = 0; i < 46; i++) {
        tower(ctx, random, night, {x: random() * W, base, w: 34 + random() * 46, h: 70 + random() * 120, day: GLASS[i % 5], night: "#111728", pane: 5});
    }
};

const montrealNear: Paint = (ctx, night) => {
    const random = seeded(27);
    const base = H * 0.67;
    const put = (x: number, w: number, h: number, i: number, dark = "#0c1120") =>
        tower(ctx, random, night, {x, base, w, h, day: GLASS[i], night: dark});

    for (let i = 0; i < 30; i++) put(random() * W, 44 + random() * 50, 60 + random() * 110, i % 5, "#0f1526");
    // Shapes borrowed from the real skyline: a cross-shaped slab with a beacon,
    // a tower with a triangular copper crown, and one with a curved face and mast.
    put(W * 0.45, 128, 262, 3);
    put(W * 0.45, 62, 282, 1);
    if (night) {
        ctx.save();
        ctx.translate(W * 0.45, base - 290);
        for (const angle of [-0.16, Math.PI - 0.1]) {
            ctx.save();
            ctx.rotate(angle);
            const beam = ctx.createLinearGradient(0, 0, 520, 0);
            beam.addColorStop(0, "rgba(255, 250, 225, 0.5)");
            beam.addColorStop(1, "rgba(255, 250, 225, 0)");
            polygon(ctx, beam, [[0, -2], [520, -26], [520, 26], [0, 2]]);
            ctx.restore();
        }
        ctx.restore();
    }
    const crown = put(W * 0.58, 92, 318, 0);
    polygon(ctx, night ? "#1c3b3a" : "#6fa796", [[crown.left, crown.top + 2], [W * 0.58, crown.top - 62], [crown.left + 92, crown.top + 2]]);
    const mast = put(W * 0.31, 76, 300, 4);
    polygon(ctx, night ? "#0c1120" : "#7f9fbb", [[mast.left, mast.top + 2], [mast.left + 76, mast.top - 34], [mast.left + 76, mast.top + 2]]);
    ctx.fillStyle = night ? "#ff6b5e" : "#8e98a2";
    ctx.fillRect(mast.left + 60, mast.top - 96, 4, 72);
    put(W * 0.7, 70, 214, 2);
    put(W * 0.2, 84, 190, 1);
    put(W * 0.82, 96, 168, 3);

    water(ctx, random, base, night);
    if (night) for (let i = 0; i < 90; i++) {
        const x = random() * W;
        ctx.fillStyle = `rgba(255, 206, 120, ${0.06 + random() * 0.16})`;
        ctx.fillRect(x, base + 3, 3 + random() * 4, 30 + random() * 100);
    }

    // Geodesic dome on the island
    const [dx, dy, r] = [W * 0.27, H * 0.79, 74];
    ctx.fillStyle = night ? "#0c1a1e" : "#7fae6c";
    ctx.beginPath();
    ctx.ellipse(W * 0.27, H * 0.82, 300, 44, 0, 0, 7);
    ctx.fill();
    if (night) halo(ctx, dx, dy - 20, 130, "130, 200, 255", 0.4);
    ctx.save();
    ctx.beginPath();
    ctx.arc(dx, dy - 14, r, 0, 7);
    ctx.rect(0, dy + 24, 0, 0);
    ctx.clip();
    ctx.fillStyle = night ? "rgba(70, 120, 170, 0.45)" : "rgba(226, 240, 244, 0.75)";
    ctx.fillRect(dx - r, dy - 14 - r, r * 2, r + 46);
    ctx.strokeStyle = night ? "#9fd4ff" : "#8a9aa4";
    ctx.lineWidth = 1.6;
    for (let i = -8; i <= 8; i++) {
        for (const slant of [-0.58, 0.58]) {
            ctx.beginPath();
            ctx.moveTo(dx + i * 19 - 100 * slant, dy - 114);
            ctx.lineTo(dx + i * 19 + 60 * slant, dy + 46);
            ctx.stroke();
        }
        ctx.beginPath();
        ctx.moveTo(dx - r, dy - 14 + i * 17);
        ctx.lineTo(dx + r, dy - 14 + i * 17);
        ctx.stroke();
    }
    ctx.restore();
    ctx.fillStyle = night ? "#0c1a1e" : "#7fae6c";
    ctx.beginPath();
    ctx.ellipse(dx, dy + 44, 130, 16, 0, 0, 7);
    ctx.fill();
    for (let i = 0; i < 26; i++) {
        const x = W * 0.09 + random() * W * 0.36;
        if (Math.abs(x - dx) > r + 6) disc(ctx, x, H * 0.8 + random() * 18, 12 + random() * 14, night ? "#0a1a1c" : ["#5f9350", "#79a95d", "#d08a4a"][i % 3]);
    }

    // Steel truss bridge with a humped main span
    const deck = H * 0.735;
    const [from, to] = [W * 0.5, W];
    const steel = night ? "#2b4a48" : "#5d8f83";
    const arch = (x: number) => {
        const t = (x - W * 0.74) / 170;
        return deck - 26 - (Math.abs(t) < 1.5 ? 74 * Math.exp(-(t * t) * 2.2) + 46 * Math.exp(-((Math.abs(t) - 0.95) ** 2) * 14) : 0);
    };
    ctx.strokeStyle = steel;
    ctx.lineWidth = 6;
    ctx.beginPath();
    for (let x = from; x <= to; x += 8) ctx.lineTo(x, arch(x));
    ctx.stroke();
    ctx.lineWidth = 2.6;
    for (let x = from, i = 0; x < to; x += 26, i++) {
        ctx.beginPath();
        ctx.moveTo(x, arch(x));
        ctx.lineTo(x, deck);
        ctx.lineTo(x + 26, i % 2 ? deck : arch(x + 26));
        ctx.stroke();
    }
    ctx.fillStyle = steel;
    ctx.fillRect(from, deck, to - from, 10);
    ctx.fillStyle = night ? "#1a2430" : "#a39a8c";
    for (const x of [W * 0.53, W * 0.63, W * 0.85, W * 0.95]) ctx.fillRect(x - 9, deck + 10, 18, 90);
    if (night) for (let x = from; x < to; x += 26) {
        halo(ctx, x, arch(x), 15, "255, 214, 140", 0.8);
        disc(ctx, x, arch(x), 2.4, "#fff1cc");
    }

    // Tree tops on the near bank
    for (let i = 0; i < 120; i++) {
        const x = random() * W;
        disc(ctx, x, H * 0.965 + random() * 40 - Math.abs(x / W - 0.5) * 60, 22 + random() * 30, night ? ["#091318", "#0b171c"][i % 2] : ["#5b8f4e", "#6da058", "#4c7f49", "#d2914c", "#c26a44"][i % 5]);
    }
};

// ---------------------------------------------------------------- Neon metropolis

const metroFar: Paint = (ctx, night) => {
    const random = seeded(33);
    for (let depth = 0; depth < 2; depth++) {
        for (let i = 0; i < 44; i++) {
            const day: [string, string] = depth ? ["#9fb6cb", "#8aa3ba"] : ["#c0d2dd", "#b0c5d2"];
            tower(ctx, random, night, {x: (i / 44) * W + random() * 30, base: H, w: 34 + random() * 50, h: H * (0.42 + depth * -0.03) + random() * 230, day, night: depth ? "#12162e" : "#1b1f3f", pane: 5, lit: 0.3 + depth * 0.1});
        }
        if (night) halo(ctx, W * 0.5, H * 0.75, 640, "190, 80, 170", 0.13);
    }
    // Broadcast tower
    const [x, base] = [W * 0.64, H * 0.7];
    polygon(ctx, night ? "#c8472f" : "#d9654a", [[x - 40, base], [x - 7, base - 330], [x - 2, base - 440], [x + 2, base - 440], [x + 7, base - 330], [x + 40, base]]);
    ctx.fillStyle = night ? "#ffe3b0" : "#fff6e8";
    for (const [y, w] of [[330, 26], [215, 40], [120, 54]]) ctx.fillRect(x - w / 2, base - y, w, 11);
    if (night) halo(ctx, x, base - 250, 220, "255, 120, 70", 0.4);
};

const metroNear: Paint = (ctx, night) => {
    const random = seeded(58);
    const base = H * 0.86;
    const spots = [[0.03, 130, 560], [0.13, 110, 400], [0.21, 120, 500], [0.3, 100, 330], [0.38, 126, 440], [0.47, 96, 280], [0.55, 116, 350], [0.71, 110, 330], [0.79, 124, 500], [0.88, 104, 400], [0.97, 134, 590]];
    const neon = ["#ff4f9a", "#38d6ff", "#ffb23e", "#8a6bff", "#3effb0"];
    spots.forEach(([fx, w, h], i) => {
        const {left, top} = tower(ctx, random, night, {x: fx * W, base, w, h, day: GLASS[i % 5], night: "#0a0d1c", pane: 8, lit: 0.5});
        const color = neon[i % 5];
        ctx.fillStyle = night ? "#0a0d1c" : GLASS[i % 5][1];
        ctx.fillRect(left + w * 0.2, top - 22, w * 0.3, 22);
        ctx.fillRect(left + w * 0.7, top - 56, 4, 56);
        if (night) disc(ctx, left + w * 0.7 + 2, top - 58, 4, "#ff5a4a");
        // Vertical signs made of plain shapes
        const [sx, sy, sh] = [left + w * 0.74, top + 50 + random() * 60, 130 + random() * 60];
        if (night) halo(ctx, sx + 14, sy + sh / 2, 130, color === "#38d6ff" ? "56, 214, 255" : color === "#ffb23e" ? "255, 178, 62" : "255, 79, 170", 0.38);
        ctx.fillStyle = night ? color : "#f4ead8";
        ctx.fillRect(sx, sy, 28, sh);
        ctx.fillStyle = night ? "#0a0d1c" : ["#c4573f", "#46688f", "#5f9350"][i % 3];
        for (let y = sy + 9; y < sy + sh - 18; y += 26) {
            if (random() > 0.5) ctx.fillRect(sx + 6, y, 16, 16);
            else disc(ctx, sx + 14, y + 8, 8, ctx.fillStyle);
        }
    });

    // Raised road with light trails
    const road = (y: number, bend: number, dark: string, light: string, trails: string[]) => {
        const at = (x: number) => y + Math.sin((x / W) * Math.PI) * bend;
        ctx.fillStyle = night ? dark : light;
        ctx.beginPath();
        for (let x = 0; x <= W; x += 24) ctx.lineTo(x, at(x));
        for (let x = W; x >= 0; x -= 24) ctx.lineTo(x, at(x) + 44);
        ctx.fill();
        for (let x = 90; x < W; x += 210) ctx.fillRect(x, at(x) + 40, 24, H);
        trails.forEach((color, i) => {
            ctx.strokeStyle = night ? color : "rgba(255, 255, 255, 0.75)";
            ctx.lineWidth = night ? 4 : 2;
            ctx.setLineDash(night ? [90 + i * 40, 26, 30, 40] : [30, 24]);
            ctx.beginPath();
            for (let x = 0; x <= W; x += 24) ctx.lineTo(x, at(x) + 11 + i * 10);
            ctx.stroke();
        });
        ctx.setLineDash([]);
    };
    ctx.fillStyle = vertical(ctx, H * 0.84, H, night ? ["#140f24", "#080814"] : ["#a9b3ad", "#87938d"]);
    ctx.fillRect(0, base - 6, W, H);
    road(H * 0.8, -46, "#171a2c", "#b7b2a6", ["#fff0c0", "#ffd98a", "#ff5548"]);
    road(H * 0.88, 38, "#1d2036", "#c8c2b4", ["#ff5548", "#ff7a5a", "#fff0c0"]);
    for (let i = 0; i < 80; i++) {
        disc(ctx, random() * W, H * 0.985 + random() * 24, 16 + random() * 22, night ? "#0a1318" : ["#6da058", "#5b8f4e", "#e6a7b4"][i % 3]);
    }
};

const VIEWS: { far: Paint; near: Paint }[] = [
    {far: lakeFar, near: lakeNear},
    {far: montrealFar, near: montrealNear},
    {far: metroFar, near: metroNear},
];

export const VIEW_COUNT = VIEWS.length;

export interface ViewLayers {
    farDay: CanvasTexture;
    farNight: CanvasTexture;
    nearDay: CanvasTexture;
    nearNight: CanvasTexture;
}

const painted = new Map<number, ViewLayers>();

/** Painted the first time a view is needed, then kept. */
export function viewLayers(index: number): ViewLayers {
    let layers = painted.get(index);
    if (!layers) {
        const {far, near} = VIEWS[index];
        layers = {farDay: layer(far, false), farNight: layer(far, true), nearDay: layer(near, false), nearNight: layer(near, true)};
        painted.set(index, layers);
    }
    return layers;
}
