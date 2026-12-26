import {useEffect, useRef} from "react";
import {useFrame} from "@react-three/fiber";

const FpsCounter = () => {
    const label = useRef<HTMLDivElement | null>(null);
    const sample = useRef({frames: 0, start: 0});

    useEffect(() => {
        const el = document.createElement("div");
        el.className =
            "pointer-events-none fixed bottom-0 right-0 z-50 rounded bg-black/60 px-1 font-mono text-[10px] text-white";
        document.body.appendChild(el);
        label.current = el;
        return () => el.remove();
    }, []);

    useFrame(({gl}) => {
        const s = sample.current;
        const now = performance.now();
        s.frames++;
        if (now - s.start < 500) return;
        if (label.current && s.start > 0) {
            const fps = Math.round((s.frames * 1000) / (now - s.start));
            label.current.textContent = `${fps} fps · ${gl.info.render.calls} draws · ${gl.getPixelRatio().toFixed(2)}x`;
        }
        s.frames = 0;
        s.start = now;
    });

    return null;
};

export default FpsCounter;
