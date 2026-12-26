import {useEffect, useRef} from "react";
import {seeded} from "../scene/seeded";

/** Height on the page, width, seconds to cross it, how far along it starts (0 to 1), and strength. */
const CLOUDS = [
    {top: "5%", width: "30vmax", seconds: 170, start: 0.12, opacity: 0.95},
    {top: "13%", width: "19vmax", seconds: 230, start: 0.7, opacity: 0.75},
    {top: "34%", width: "24vmax", seconds: 200, start: 0.93, opacity: 0.8},
    {top: "52%", width: "17vmax", seconds: 260, start: 0.03, opacity: 0.65},
    {top: "66%", width: "31vmax", seconds: 180, start: 0.8, opacity: 0.9},
    {top: "79%", width: "21vmax", seconds: 220, start: 0.2, opacity: 0.75},
];

const [WIDTH, HEIGHT] = [512, 256];

/** Soft round puffs on a flat base: warm shade first, then light from above. */
function paintCloud(canvas: HTMLCanvasElement, seed: number) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const random = seeded(seed);
    ctx.clearRect(0, 0, WIDTH, HEIGHT);
    const puffs = Array.from({length: 15}, (_, i) => {
        const along = (i + 0.5) / 15;
        const bulge = Math.sin(along * Math.PI);
        const r = 24 + bulge * 42 + random() * 16;
        return {x: 80 + along * (WIDTH - 160) + (random() - 0.5) * 24, y: 186 - r * 0.62 - bulge * random() * 38, r};
    });
    for (const [color, down, size] of [["226, 184, 136", 12, 1.02], ["255, 250, 240", -4, 1]] as const) {
        for (const {x, y, r} of puffs) {
            const soft = ctx.createRadialGradient(x, y + down, 0, x, y + down, r * size);
            soft.addColorStop(0, `rgba(${color}, 0.8)`);
            soft.addColorStop(0.55, `rgba(${color}, 0.5)`);
            soft.addColorStop(1, `rgba(${color}, 0)`);
            ctx.fillStyle = soft;
            ctx.fillRect(0, 0, WIDTH, HEIGHT);
        }
    }
}

/** Slow clouds behind the room by day. The night sky covers them, so they rest then. */
const Clouds = ({paused}: { paused: boolean }) => {
    const group = useRef<HTMLDivElement>(null);

    useEffect(() => {
        group.current?.querySelectorAll("canvas").forEach((canvas, i) => paintCloud(canvas, 17 + i * 29));
    }, []);

    return (
        <div ref={group} aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
            {CLOUDS.map(({top, width, seconds, start, opacity}) => (
                <div key={top} className="cloud" style={{
                    top, opacity, animationDuration: `${seconds}s`, animationDelay: `${-seconds * start}s`,
                    animationPlayState: paused ? "paused" : "running",
                }}>
                    <canvas width={WIDTH} height={HEIGHT} style={{width}}/>
                </div>
            ))}
        </div>
    );
};

export default Clouds;
