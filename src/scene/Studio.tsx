import {useEffect, useState} from "react";
import {Canvas, useThree} from "@react-three/fiber";
import {ContactShadows, PerformanceMonitor} from "@react-three/drei";
import {NeutralToneMapping} from "three";
import OrbitRig from "../camera/OrbitRig";
import {useStudio} from "../store/studio";
import Atmosphere from "./Atmosphere";
import {CanvasCursor} from "./Interactive";
import FpsCounter from "./FpsCounter";
import Furniture from "./Furniture";
import {ROOM} from "./layout";
import Lighting from "./Lighting";
import {loadDetails} from "./models";
import PaperPlane from "./PaperPlane";
import Room from "./Room";
import Stars from "./Stars";

/** Shown while developing, or on any build with ?fps in the address. */
const SHOW_FPS = import.meta.env.DEV || new URLSearchParams(window.location.search).has("fps");

const isTouch = window.matchMedia("(pointer: coarse)").matches;
const MAX_DPR = Math.min(window.devicePixelRatio, isTouch ? 2.25 : 2);
const MIN_DPR = Math.min(isTouch ? 1.5 : 1, MAX_DPR);

/** Prepares all shaders in the background, so the page never freezes while the room appears. */
const Warmup = () => {
    const {gl, scene, camera} = useThree();

    useEffect(() => {
        let cancelled = false;
        const {setReady} = useStudio.getState();
        const show = () => {
            if (!cancelled) setReady(true);
        };
        gl.compileAsync(scene, camera).then(show, show);
        return () => {
            cancelled = true;
            setReady(false);
        };
    }, [gl, scene, camera]);

    return null;
};

/** Sharpens the models once the room is up, while the visitor is still on the intro page. */
const Details = () => {
    const gl = useThree((s) => s.gl);

    useEffect(() => {
        const stop = new AbortController();
        void loadDetails(gl, stop.signal);
        return () => stop.abort();
    }, [gl]);

    return null;
};

const Studio = () => {
    const [dpr, setDpr] = useState(MAX_DPR);
    const ready = useStudio((s) => s.ready);
    const [settled, setSettled] = useState(false);

    // Loading is always slow for a moment, and that should not cost sharpness.
    useEffect(() => {
        if (!ready) return;
        const timer = setTimeout(() => setSettled(true), 3000);
        return () => clearTimeout(timer);
    }, [ready]);

    return (
        <Canvas
            frameloop={ready ? "always" : "never"}
            shadows="percentage"
            dpr={dpr}
            camera={{fov: 30, near: 0.2, far: 80, position: [14, 12, 16]}}
            gl={{toneMapping: NeutralToneMapping, powerPreference: "high-performance"}}
            aria-label="3D model of a studio room"
        >
            {/* Lowers the resolution on devices that can't keep up. */}
            {settled && <PerformanceMonitor
                // Without a reachable upper bound, a 60 Hz screen would never get its sharpness back.
                bounds={() => (isTouch ? [50, 57] : [38, 54])}
                flipflops={4}
                onChange={({factor}) => setDpr(MIN_DPR + (MAX_DPR - MIN_DPR) * factor)}
                onFallback={() => setDpr((MIN_DPR + MAX_DPR) / 2)}
                factor={1}
            />}
            <CanvasCursor/>
            <OrbitRig/>
            <Lighting/>
            <Room/>
            <Furniture/>
            <Atmosphere/>
            <Stars/>
            <PaperPlane/>
            {/* Rendered once: soft dark edges where furniture meets the floor. */}
            <ContactShadows frames={1} position={[0, 0.003, 0]} scale={ROOM.size} far={0.5} blur={1.6} opacity={0.5}
                            resolution={512} color="#4a2a14"/>
            <Warmup/>
            {ready && <Details/>}
            {SHOW_FPS && <FpsCounter/>}
        </Canvas>
    );
};

export default Studio;
