import {CanvasTexture, NearestFilter, RepeatWrapping, SRGBColorSpace} from "three";
import type {Project} from "../content/projects";
import type {Page} from "../content/pages";
import {profile} from "../content/profile";
import {work} from "../content/work";

/** Small seeded generator, so textures look the same on every visit. */
export function seeded(seed: number) {
    let s = seed;
    return () => {
        s = (s * 16807) % 2147483647;
        return s / 2147483647;
    };
}

type Ctx = CanvasRenderingContext2D;

export function paint(width: number, height: number, draw: (ctx: Ctx) => void) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    draw(canvas.getContext("2d")!);
    const texture = new CanvasTexture(canvas);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 8;
    return texture;
}

/** Wavy lines along x that tile in both directions. */
function grain(ctx: Ctx, random: () => number, size: number, top: number, height: number, lines: number, color: string) {
    ctx.strokeStyle = color;
    for (let i = 0; i < lines; i++) {
        const y = top + random() * height;
        const sway = 1 + random() * 3;
        const phase = random() * Math.PI * 2;
        ctx.lineWidth = 0.6 + random() * 1.8;
        ctx.beginPath();
        for (let x = 0; x <= size; x += 16) {
            const wave = Math.sin((x / size) * Math.PI * 2 + phase) * sway + Math.sin((x / size) * Math.PI * 6 + phase);
            ctx.lineTo(x, Math.min(top + height - 2, Math.max(top + 2, y + wave)));
        }
        ctx.stroke();
    }
}

export function floorTexture() {
    const texture = paint(1024, 1024, (ctx) => {
        const random = seeded(7);
        const tones = ["#cf9c69", "#c79260", "#d6a674", "#c28c5a", "#d1a06f"];
        const rows = 8;
        const h = 1024 / rows;
        for (let row = 0; row < rows; row++) {
            const offset = random() * 512;
            for (let i = 0; i < 2; i++) {
                const x = offset + i * 512;
                ctx.fillStyle = tones[Math.floor(random() * tones.length)];
                // Repeat to the side so planks that cross the edge tile cleanly.
                for (const left of [x, x - 1024]) ctx.fillRect(left, row * h, 512, h);
            }
            grain(ctx, random, 1024, row * h, h, 11, "rgba(120, 72, 36, 0.13)");
            ctx.fillStyle = "rgba(84, 48, 22, 0.5)";
            for (const x of [offset, offset + 512]) ctx.fillRect(x, row * h, 3, h);
            ctx.fillRect(0, row * h, 1024, 3);
            ctx.fillStyle = "rgba(255, 236, 205, 0.25)";
            ctx.fillRect(0, row * h + 3, 1024, 2);
        }
    });
    texture.wrapS = texture.wrapT = RepeatWrapping;
    return texture;
}

/** Near-white grain that is multiplied with each wood colour. */
export function grainTexture() {
    const texture = paint(512, 512, (ctx) => {
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, 512, 512);
        grain(ctx, seeded(31), 512, 0, 512, 60, "rgba(96, 54, 24, 0.2)");
    });
    texture.wrapS = texture.wrapT = RepeatWrapping;
    texture.repeat.set(1.6, 1.6);
    return texture;
}

export function rugTexture() {
    return paint(1024, 1024, (ctx) => {
        const rings: [number, string][] = [
            [512, "#c4694a"], [470, "#f2ddb8"], [440, "#d98f4e"], [405, "#f2ddb8"], [300, "#7f9c86"], [272, "#f2ddb8"], [120, "#d98f4e"], [92, "#f6e6c8"],
        ];
        for (const [r, color] of rings) {
            ctx.fillStyle = color;
            ctx.beginPath();
            ctx.arc(512, 512, r, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.fillStyle = "#c4694a";
        for (let i = 0; i < 24; i++) {
            ctx.save();
            ctx.translate(512, 512);
            ctx.rotate((i / 24) * Math.PI * 2);
            ctx.beginPath();
            ctx.moveTo(0, -388);
            ctx.lineTo(24, -352);
            ctx.lineTo(0, -316);
            ctx.lineTo(-24, -352);
            ctx.fill();
            ctx.restore();
        }
        // Woven rings
        ctx.strokeStyle = "rgba(90, 50, 25, 0.1)";
        ctx.lineWidth = 2;
        for (let r = 8; r < 512; r += 8) {
            ctx.beginPath();
            ctx.arc(512, 512, r, 0, Math.PI * 2);
            ctx.stroke();
        }
    });
}

/** Original 16 x 16 pixel textures for the grass block. */
export function grassBlockTexture(face: "top" | "side" | "bottom") {
    const texture = paint(16, 16, (ctx) => {
        const random = seeded(face === "top" ? 3 : face === "side" ? 5 : 9);
        const pick = (tones: string[]) => tones[Math.floor(random() * tones.length)];
        const grass = ["#6aa544", "#74b04c", "#5f9a3c", "#7dba55"];
        const dirt = ["#866043", "#79553a", "#93694a", "#6c4b33"];
        for (let x = 0; x < 16; x++) {
            const fringe = 3 + Math.floor(random() * 3);
            for (let y = 0; y < 16; y++) {
                const isGrass = face === "top" || (face === "side" && y < fringe);
                ctx.fillStyle = pick(isGrass ? grass : dirt);
                ctx.fillRect(x, y, 1, 1);
            }
        }
    });
    texture.magFilter = NearestFilter;
    return texture;
}

const FONT = "Montserrat, sans-serif";

function roundRect(ctx: Ctx, x: number, y: number, w: number, h: number, r: number, color: string) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.fill();
}

/** Splits text into lines that fit, using the font already set. */
function wrap(ctx: Ctx, text: string, width: number) {
    const lines: string[] = [];
    for (const word of text.split(" ")) {
        const last = lines.length - 1;
        if (last >= 0 && ctx.measureText(`${lines[last]} ${word}`).width <= width) lines[last] += ` ${word}`;
        else lines.push(word);
    }
    return lines;
}

/** The computer desktop: a window listing education and jobs from the content files. */
export function screenTexture() {
    return paint(1280, 740, (ctx) => {
        const sky = ctx.createLinearGradient(0, 0, 1280, 740);
        sky.addColorStop(0, "#2f5d73");
        sky.addColorStop(1, "#d98e52");
        ctx.fillStyle = sky;
        ctx.fillRect(0, 0, 1280, 740);

        roundRect(ctx, 70, 54, 1140, 610, 22, "#fff8ec");
        ctx.fillStyle = "#f0dcbd";
        ctx.beginPath();
        ctx.roundRect(70, 54, 1140, 58, [22, 22, 0, 0]);
        ctx.fill();
        ["#d9694f", "#e3a857", "#7f9c86"].forEach((color, i) => roundRect(ctx, 98 + i * 34, 73, 20, 20, 10, color));

        ctx.fillStyle = "#46301f";
        ctx.font = `700 52px ${FONT}`;
        ctx.fillText(profile.title, 120, 195);

        const entries = [
            {title: profile.education.school, detail: profile.education.degree, color: "#b5523f"},
            ...work.flatMap(({company, jobs}) =>
                jobs.map(({title, period}) => ({title, detail: `${company}, ${period}`, color: "#46688f"}))),
        ].slice(0, 3);
        entries.forEach(({title, detail, color}, i) => {
            const y = 238 + i * 134;
            roundRect(ctx, 120, y, 1040, 114, 16, "#f7e8cf");
            roundRect(ctx, 120, y, 14, 114, 7, color);
            ctx.fillStyle = "#46301f";
            ctx.font = `700 36px ${FONT}`;
            ctx.fillText(title, 164, y + 50);
            ctx.font = `400 29px ${FONT}`;
            ctx.fillText(detail, 164, y + 92);
        });

        roundRect(ctx, 490, 684, 300, 40, 20, "rgba(255, 248, 236, 0.55)");
        ["#d9694f", "#e3a857", "#7f9c86", "#46688f"].forEach((color, i) => roundRect(ctx, 520 + i * 66, 691, 26, 26, 8, color));
    });
}

/** A book cover with the project's name and screenshot. */
export function coverTexture(project: Project, image: CanvasImageSource & { width: number; height: number }, color: string) {
    return paint(600, 776, (ctx) => {
        ctx.fillStyle = color;
        ctx.fillRect(0, 0, 600, 776);
        ctx.fillStyle = "rgba(0, 0, 0, 0.16)";
        ctx.fillRect(0, 0, 34, 776);
        ctx.strokeStyle = "#f2d9a8";
        ctx.lineWidth = 5;
        ctx.strokeRect(62, 32, 508, 712);

        // Crop tall screenshots; wide ones are shown whole.
        const [x, w] = [90, 452];
        const h = Math.min(380, (w * image.height) / image.width);
        const y = 60 + (380 - h) / 2;
        const scale = Math.max(w / image.width, h / image.height);
        const [sw, sh] = [w / scale, h / scale];
        ctx.drawImage(image, (image.width - sw) / 2, 0, sw, sh, x, y, w, h);
        ctx.strokeRect(x, y, w, h);

        ctx.fillStyle = "#fff6e6";
        ctx.textAlign = "center";
        let size = 66;
        do {
            ctx.font = `700 ${size}px ${FONT}`;
            size -= 2;
        } while (ctx.measureText(project.name).width > 450);
        ctx.fillText(project.name, 316, 545);
        ctx.font = `400 27px ${FONT}`;
        const tools = project.facts.slice(0, 2).map((fact) => fact.value).join(", ");
        wrap(ctx, tools, 440).forEach((line, i) => ctx.fillText(line, 316, 608 + i * 38));
    });
}

export function clockTexture() {
    return paint(256, 256, (ctx) => {
        ctx.fillStyle = "#fffaf0";
        ctx.fillRect(0, 0, 256, 256);
        ctx.fillStyle = "#46301f";
        for (let i = 0; i < 12; i++) {
            ctx.save();
            ctx.translate(128, 128);
            ctx.rotate((i / 12) * Math.PI * 2);
            const major = i % 3 === 0;
            ctx.fillRect(major ? -4 : -2, -112, major ? 8 : 4, major ? 24 : 14);
            ctx.restore();
        }
    });
}

/** A soft white dot, used for stars and bulb halos. */
export function glowTexture() {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 64;
    const ctx = canvas.getContext("2d")!;
    const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    gradient.addColorStop(0, "rgba(255, 255, 255, 1)");
    gradient.addColorStop(0.25, "rgba(255, 255, 255, 0.8)");
    gradient.addColorStop(0.5, "rgba(255, 255, 255, 0.18)");
    gradient.addColorStop(1, "rgba(255, 255, 255, 0)");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 64, 64);
    return new CanvasTexture(canvas);
}

/** One printed page of a project's book. */
export function pageTexture(project: Project, page: Page, image: CanvasImageSource & { width: number; height: number }, side: "left" | "right") {
    return paint(700, 900, (ctx) => {
        ctx.fillStyle = "#fffaf0";
        ctx.fillRect(0, 0, 700, 900);
        // Shading towards the spine
        const spine = side === "left" ? 700 : 0;
        const shade = ctx.createLinearGradient(spine, 0, side === "left" ? 560 : 140, 0);
        shade.addColorStop(0, "rgba(120, 80, 45, 0.3)");
        shade.addColorStop(1, "rgba(120, 80, 45, 0)");
        ctx.fillStyle = shade;
        ctx.fillRect(0, 0, 700, 900);

        ctx.fillStyle = "#46301f";
        if (page.kind === "picture") {
            const w = 580;
            const h = (w * image.height) / image.width;
            const y = (900 - h) / 2 - 20;
            roundRect(ctx, 50, y - 10, w + 20, h + 20, 6, "#ffffff");
            ctx.strokeStyle = "#e2cfae";
            ctx.lineWidth = 2;
            ctx.strokeRect(50, y - 10, w + 20, h + 20);
            ctx.drawImage(image, 60, y, w, h);
            return;
        }
        if (page.kind === "story") {
            ctx.font = `700 62px ${FONT}`;
            ctx.fillText(project.name, 70, 170);
            ctx.fillStyle = "#d98e32";
            ctx.fillRect(70, 200, 90, 7);
            ctx.fillStyle = "#46301f";
            ctx.font = `400 38px ${FONT}`;
            wrap(ctx, project.description, 560).forEach((line, i) => ctx.fillText(line, 70, 285 + i * 58));
            return;
        }
        if (page.title) {
            ctx.font = `700 48px ${FONT}`;
            ctx.fillText(page.title, 70, 150);
            ctx.fillStyle = "#d98e32";
            ctx.fillRect(70, 178, 90, 7);
        }
        page.facts.forEach(({label, value}, i) => {
            const y = 275 + i * 180;
            ctx.fillStyle = "#8a6a4c";
            ctx.font = `400 32px ${FONT}`;
            ctx.fillText(label, 70, y);
            ctx.fillStyle = "#46301f";
            ctx.font = `700 42px ${FONT}`;
            ctx.fillText(value, 70, y + 56);
        });
    });
}
