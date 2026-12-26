import {CanvasTexture, SRGBColorSpace} from "three";
import {seeded} from "../seeded";

/** A still life of the owner's hobbies that paints itself, stroke by stroke. */
const W = 768;
const H = 960;

type Ctx = CanvasRenderingContext2D;

function shape(ctx: Ctx, color: string | CanvasGradient, draw: () => void) {
    ctx.fillStyle = color;
    ctx.beginPath();
    draw();
    ctx.fill();
}

function gradient(ctx: Ctx, x0: number, y0: number, x1: number, y1: number, ...colors: string[]) {
    const g = ctx.createLinearGradient(x0, y0, x1, y1);
    colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
    return g;
}

/** The smooth picture that the brush strokes copy their colours from. */
function sketch(ctx: Ctx) {
    ctx.fillStyle = gradient(ctx, 0, 0, 0, 650, "#294a6b", "#6d7fa0", "#e79a6a", "#f8cf85");
    ctx.fillRect(0, 0, W, 660);
    shape(ctx, "#fff0b8", () => ctx.arc(560, 430, 62, 0, 7));
    shape(ctx, "rgba(255, 226, 150, 0.35)", () => ctx.arc(560, 430, 118, 0, 7));
    for (const [y, height, color] of [[520, 90, "#8b7296"], [575, 70, "#5d6a86"], [625, 50, "#3c5a5e"]] as const) {
        shape(ctx, color, () => {
            ctx.moveTo(0, 700);
            for (let x = 0; x <= W; x += 16) ctx.lineTo(x, y - Math.abs(Math.sin(x * 0.0065 + y)) * height);
            ctx.lineTo(W, 700);
        });
    }
    // Table
    ctx.fillStyle = gradient(ctx, 0, 660, 0, H, "#b06a3a", "#7a3f24");
    ctx.fillRect(0, 655, W, H - 655);
    ctx.fillStyle = "#d89a5e";
    ctx.fillRect(0, 655, W, 12);
    shape(ctx, "rgba(58, 26, 18, 0.55)", () => ctx.ellipse(300, 850, 215, 34, 0, 0, 7));
    shape(ctx, "rgba(58, 26, 18, 0.5)", () => ctx.ellipse(610, 900, 130, 22, 0, 0, 7));

    // Guitar
    ctx.save();
    ctx.translate(275, 850);
    ctx.rotate(-0.1);
    const body = (grow: number) => () => {
        ctx.moveTo(0, grow);
        for (const side of [1, -1]) {
            const x = (value: number) => side * (value + grow);
            const half = [[96, 0, 150, -44, 150, -132], [150, -200, 92, -212, 92, -268], [92, -312, 112, -322, 112, -368], [112, -420, 72, -446, 0, -446 - grow]];
            // Down the right side first, then back up the left.
            if (side === 1) {
                for (const [a, b, c, d, e, f] of half) ctx.bezierCurveTo(x(a), b, x(c), d, e ? x(e) : 0, f);
            } else {
                ctx.bezierCurveTo(x(72), -446, x(112), -420, x(112), -368);
                ctx.bezierCurveTo(x(112), -322, x(92), -312, x(92), -268);
                ctx.bezierCurveTo(x(92), -212, x(150), -200, x(150), -132);
                ctx.bezierCurveTo(x(150), -44, x(96), 0, 0, grow);
            }
        }
    };
    shape(ctx, "#5a2616", body(12));
    shape(ctx, gradient(ctx, -140, -400, 140, 0, "#f9d28a", "#e6a04c", "#b9682a"), body(0));
    shape(ctx, "#8d3d1c", () => ctx.arc(0, -292, 56, 0, 7));
    shape(ctx, "#2b1510", () => ctx.arc(0, -292, 44, 0, 7));
    ctx.fillStyle = "#3a1d14";
    ctx.fillRect(-70, -112, 140, 20);
    ctx.fillRect(-20, -720, 40, 440);
    shape(ctx, "#6b301b", () => ctx.roundRect(-32, -812, 64, 104, 8));
    ctx.fillStyle = "#f7e5bd";
    for (const y of [-792, -764, -736]) for (const x of [-46, 34]) ctx.fillRect(x, y, 13, 12);
    ctx.strokeStyle = "#fff1cc";
    ctx.lineWidth = 2.4;
    for (let i = -2; i <= 2; i++) {
        ctx.beginPath();
        ctx.moveTo(i * 7, -104);
        ctx.lineTo(i * 6, -712);
        ctx.stroke();
    }
    ctx.restore();

    // Jar of brushes
    const brushes = [[508, -0.2, "#d9694f"], [540, 0.03, "#3f74b5"], [566, 0.24, "#f0b545"]] as const;
    for (const [x, lean, color] of brushes) {
        ctx.save();
        ctx.translate(x, 660);
        ctx.rotate(lean);
        ctx.fillStyle = "#c98e55";
        ctx.fillRect(-5, -150, 10, 170);
        ctx.fillStyle = "#e6dfd0";
        ctx.fillRect(-7, -168, 14, 24);
        shape(ctx, color, () => ctx.ellipse(0, -188, 12, 28, 0, 0, 7));
        ctx.restore();
    }
    shape(ctx, gradient(ctx, 480, 0, 596, 0, "#a9d0cf", "#5d9596", "#36646b"), () => ctx.roundRect(480, 640, 116, 146, 16));

    // Bat and ball
    ctx.save();
    ctx.translate(606, 778);
    ctx.rotate(-0.4);
    shape(ctx, "#e9b878", () => ctx.roundRect(-23, 40, 46, 138, 12));
    shape(ctx, "#7c1a1c", () => ctx.ellipse(0, -10, 86, 88, 0, 0, 7));
    shape(ctx, gradient(ctx, -80, -80, 80, 80, "#f0604a", "#c42f2d"), () => ctx.ellipse(-3, -13, 80, 82, 0, 0, 7));
    // Bare wood where the blade meets the handle
    shape(ctx, "#e9b878", () => {
        ctx.moveTo(-50, 52);
        ctx.lineTo(50, 52);
        ctx.lineTo(24, 100);
        ctx.lineTo(-24, 100);
    });
    ctx.restore();
    shape(ctx, gradient(ctx, 670, 820, 730, 890, "#ffffff", "#f3d9b0"), () => ctx.arc(530, 890, 34, 0, 7));
}

interface Stroke {
    x: number;
    y: number;
    length: number;
    width: number;
    angle: number;
    color: string;
}

/** Big loose strokes first, then finer ones, as a painter would work. */
function plan(): Stroke[] {
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d", {willReadFrequently: true})!;
    sketch(ctx);
    const {data} = ctx.getImageData(0, 0, W, H);
    const light = (x: number, y: number) => {
        const i = (Math.min(H - 1, Math.max(0, y | 0)) * W + Math.min(W - 1, Math.max(0, x | 0))) * 4;
        return data[i] * 0.3 + data[i + 1] * 0.59 + data[i + 2] * 0.11;
    };
    const random = seeded(77);
    const strokes: Stroke[] = [];
    for (const [count, width, detail] of [[420, 46, false], [1300, 24, false], [3600, 11, false], [5200, 5.5, true], [12000, 3, true]] as const) {
        for (let i = 0; i < count; i++) {
            const x = random() * W;
            const y = random() * H;
            const gx = light(x + width / 2, y) - light(x - width / 2, y);
            const gy = light(x, y + width / 2) - light(x, y - width / 2);
            const edge = Math.hypot(gx, gy);
            // Fine strokes are only spent where there is something to describe.
            if (detail && edge < 14) continue;
            const at = ((y | 0) * W + (x | 0)) * 4;
            const shift = (random() - 0.5) * (detail ? 12 : 26);
            strokes.push({
                x, y, width: width * (0.7 + random() * 0.6),
                length: width * (edge > 25 ? 2 : 3.2) * (0.7 + random() * 0.6),
                // Strokes follow the edges, and wander where the picture is calm.
                angle: edge > 6 ? Math.atan2(gx, -gy) : Math.sin(x * 0.006) * 0.5 + Math.cos(y * 0.008) * 0.6,
                color: `rgb(${data[at] + shift}, ${data[at + 1] + shift}, ${data[at + 2] + shift * 0.8})`,
            });
        }
    }
    return strokes;
}

export function createPainting() {
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d")!;
    const texture = new CanvasTexture(canvas);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 8;
    let strokes: Stroke[] = [];
    let done = 0;

    const dab = ({x, y, length, width, angle, color}: Stroke) => {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(angle);
        ctx.lineCap = "round";
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.92;
        ctx.lineWidth = width;
        ctx.beginPath();
        ctx.moveTo(-length / 2, 0);
        ctx.quadraticCurveTo(0, width * 0.35, length / 2, 0);
        ctx.stroke();
        // Bristle marks: a light and a dark line along the stroke
        ctx.globalAlpha = 0.13;
        ctx.lineWidth = Math.max(0.8, width * 0.1);
        for (const [offset, tone] of [[-0.26, "#ffffff"], [0.28, "#1a0d08"]] as const) {
            ctx.strokeStyle = tone;
            ctx.beginPath();
            ctx.moveTo(-length / 2, width * offset);
            ctx.lineTo(length / 2, width * offset);
            ctx.stroke();
        }
        ctx.restore();
    };

    return {
        texture,
        /** Paints up to a share of the whole picture, from 0 to 1. */
        paintTo(share: number) {
            if (!strokes.length) strokes = plan();
            const goal = Math.round(strokes.length * Math.min(1, share));
            if (goal < done || (goal === 0 && done === 0)) {
                ctx.fillStyle = "#f4e8d2";
                ctx.fillRect(0, 0, W, H);
                done = 0;
            }
            for (; done < goal; done++) dab(strokes[done]);
            texture.needsUpdate = true;
        },
    };
}
