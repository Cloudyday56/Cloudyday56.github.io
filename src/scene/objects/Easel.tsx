import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {MathUtils, MeshStandardMaterial, type Group} from "three";
import {useStudio} from "../../store/studio";
import {Interactive} from "../Interactive";
import {LIVE} from "../live";
import {Model} from "../Model";
import {createPainting} from "./painting";

const CANVAS = {w: 0.72, h: 0.9, y: 1.12};
/** How far the easel leans back, as in art/decor.py. */
const LEAN = -0.13;
/** Seconds to paint the picture while the visitor watches, and in the background. */
const PAINT_TIME = 9;
const QUICK_TIME = 1.5;

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

/** A picture that wipes itself clean and is painted again whenever the easel is opened. */
const Canvas = () => {
    const painting = useMemo(createPainting, []);
    const material = useMemo(() => new MeshStandardMaterial({map: painting.texture, roughness: 0.62}), [painting]);
    const brush = useRef<Group>(null);
    // Starts blank and is painted behind the intro page, so the room does not wait for it.
    const progress = useRef(0);
    const wasOpen = useRef(false);

    useFrame(({clock}, delta) => {
        if (!brush.current) return;
        const open = useStudio.getState().focus === "about";
        if (open && !wasOpen.current && !reducedMotion.matches) progress.current = -0.09;
        wasOpen.current = open;
        const painted = progress.current;
        brush.current.visible = open && painted < 1;
        if (painted >= 1) return;

        progress.current = Math.min(1, painted + Math.min(delta, 0.05) / (open ? PAINT_TIME : QUICK_TIME));
        // Loose blocks of colour go down quickly, and the details take their time.
        painting.paintTo(MathUtils.clamp(progress.current, 0, 1) ** 1.5);

        const t = clock.elapsedTime;
        const leaving = MathUtils.smoothstep(progress.current, 0.93, 1);
        const calm = 1 - MathUtils.clamp(progress.current, 0, 1) * 0.5;
        brush.current.position.set(
            Math.sin(t * 2.3) * 0.2 + Math.sin(t * 9.1) * 0.07 * calm + leaving * 0.5,
            CANVAS.y + Math.sin(t * 1.7 + 1) * 0.27 + Math.cos(t * 7.7) * 0.05 * calm,
            0.035 + Math.abs(Math.sin(t * 8)) * 0.012 + leaving * 0.15,
        );
        brush.current.rotation.set(0.75, 0, -0.6 + Math.sin(t * 9.1) * 0.12);
    });

    return (
        <>
            <mesh position={[0, CANVAS.y, 0.0265]} material={material} receiveShadow>
                <planeGeometry args={[CANVAS.w - 0.012, CANVAS.h - 0.012]}/>
            </mesh>
            {/* The origin is the tip of the bristles. */}
            <group ref={brush} userData={LIVE} visible={false}>
                <Model name="easel" part="brush"/>
            </group>
        </>
    );
};

/** A painter's easel. Opening it introduces the owner while the picture paints itself. */
export const Easel = () => (
    <>
        <Interactive station="about" marker={[0, 1.86, -0.1]}>
            <Model name="easel" part="easel"/>
            <group rotation-x={LEAN}><Canvas/></group>
        </Interactive>
        {/* A low stool with a palette and a jar of brushes */}
        <group position={[0.68, 0, 0.12]}>
            <Model name="lounge" part="stool"/>
            <Model name="easel" part="kit"/>
        </group>
    </>
);
