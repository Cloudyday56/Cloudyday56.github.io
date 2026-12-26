import {useEffect, useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {SpriteMaterial, type Group, type Sprite} from "three";
import {startMusic, stopMusic} from "../../audio/music";
import {useStudio} from "../../store/studio";
import {Egg} from "../Egg";
import {Model} from "../Model";
import {ignorePointer} from "../pointer";
import {paint} from "../textures";

const NOTES = 6;

function noteTexture(double: boolean) {
    return paint(64, 64, (ctx) => {
        ctx.fillStyle = ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 5;
        const head = (x: number, y: number) => {
            ctx.beginPath();
            ctx.ellipse(x, y, 9, 7, -0.4, 0, 7);
            ctx.fill();
        };
        head(18, 50);
        ctx.beginPath();
        if (double) {
            head(46, 45);
            ctx.moveTo(24.5, 49);
            ctx.lineTo(24.5, 16);
            ctx.lineTo(52.5, 11);
            ctx.lineTo(52.5, 44);
        } else {
            ctx.moveTo(24.5, 49);
            ctx.lineTo(24.5, 10);
            ctx.quadraticCurveTo(28, 22, 42, 28);
        }
        ctx.stroke();
    });
}

/** Plays the background music. The cone pulses and notes drift up while it is on. */
export const Speaker = ({position}: { position: [number, number, number] }) => {
    const music = useStudio((s) => s.music);
    const cones = useRef<Group>(null);
    const notes = useRef<(Sprite | null)[]>([]);
    const strength = useRef(0);
    const materials = useMemo(() => {
        const maps = [noteTexture(false), noteTexture(true)];
        const colors = ["#e3863d", "#4d8f7a", "#c4573f"];
        return Array.from({length: NOTES}, (_, i) => new SpriteMaterial({
            map: maps[i % 2], color: colors[i % 3], transparent: true, opacity: 0, depthWrite: false, toneMapped: false,
        }));
    }, []);

    useEffect(() => {
        if (!music) return;
        startMusic();
        return stopMusic;
    }, [music]);

    useFrame(({clock}, delta) => {
        const goal = music ? 1 : 0;
        if (strength.current === goal && !music) return;
        strength.current = Math.max(0, Math.min(1, strength.current + (music ? delta : -delta * 1.5)));
        const time = clock.elapsedTime;
        if (cones.current) cones.current.position.z = strength.current * 0.006 * Math.max(0, Math.sin(time * 6.9));
        notes.current.forEach((note, i) => {
            if (!note) return;
            const t = (time / 4.2 + i / NOTES) % 1;
            note.position.set(0.05 + Math.sin(t * 6 + i * 2) * 0.1 + t * 0.12, 0.38 + t * 0.62, 0.12 + t * 0.12);
            note.scale.setScalar(0.1 + 0.07 * Math.sin(Math.PI * t));
            materials[i].opacity = strength.current * Math.sin(Math.PI * t);
            note.visible = strength.current > 0;
        });
    });

    return (
        <group position={position}>
            <Egg onActivate={useStudio.getState().toggleMusic}>
                <Model name="extras" part="speaker"/>
                <group ref={cones}><Model name="extras" part="cones"/></group>
            </Egg>
            {materials.map((material, i) => (
                <sprite key={i} ref={(sprite) => void (notes.current[i] = sprite)} material={material} visible={false}
                        raycast={ignorePointer}/>
            ))}
        </group>
    );
};
