import {useEffect, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import type {Group} from "three";
import {startMusic, stopMusic} from "../../audio/music";
import {useStudio} from "../../store/studio";
import {Egg} from "../Egg";
import {Model} from "../Model";
import {MusicNotes} from "./MusicNotes";

const isPlaying = () => useStudio.getState().music;

/** Plays the background music. The cone pulses and notes drift up while it is on. */
export const Speaker = ({position}: { position: [number, number, number] }) => {
    const music = useStudio((s) => s.music);
    const cones = useRef<Group>(null);
    const strength = useRef(0);

    useEffect(() => {
        if (!music) return;
        startMusic();
        return stopMusic;
    }, [music]);

    useFrame(({clock}, delta) => {
        if (!music && strength.current === 0) return;
        strength.current = Math.max(0, Math.min(1, strength.current + (music ? delta : -delta * 1.5)));
        if (cones.current) cones.current.position.z = strength.current * 0.006 * Math.max(0, Math.sin(clock.elapsedTime * 6.9));
    });

    return (
        <group position={position}>
            <Egg onActivate={useStudio.getState().toggleMusic}>
                <Model name="extras" part="speaker"/>
                <group ref={cones}><Model name="extras" part="cones"/></group>
            </Egg>
            <MusicNotes playing={isPlaying} position={[0.05, 0.38, 0.12]}/>
        </group>
    );
};
