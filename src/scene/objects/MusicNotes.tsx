import {useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {SpriteMaterial, type Sprite} from "three";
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

const COLORS = {
    /** For in front of the pale walls. */
    bold: ["#e3863d", "#4d8f7a", "#c4573f"],
    /** For in front of the floor. */
    light: ["#fff4dc", "#8fe0c6", "#ffd873"],
};

interface MusicNotesProps {
    /** Asked on every frame. */
    playing: () => boolean;
    position: [number, number, number];
    tone?: keyof typeof COLORS;
    /** Size of the notes; 1 is normal. */
    size?: number;
}

/** Music notes that drift up while something plays. */
export const MusicNotes = ({playing, position, tone = "bold", size = 1}: MusicNotesProps) => {
    const notes = useRef<(Sprite | null)[]>([]);
    const strength = useRef(0);
    const materials = useMemo(() => {
        const maps = [noteTexture(false), noteTexture(true)];
        return Array.from({length: NOTES}, (_, i) => new SpriteMaterial({
            map: maps[i % 2], color: COLORS[tone][i % 3], transparent: true, opacity: 0, depthWrite: false, toneMapped: false,
        }));
    }, [tone]);

    useFrame(({clock}, delta) => {
        const on = playing();
        if (!on && strength.current === 0) return;
        strength.current = Math.max(0, Math.min(1, strength.current + (on ? delta * 4 : -delta * 0.9)));
        notes.current.forEach((note, i) => {
            if (!note) return;
            const t = (clock.elapsedTime / 4.2 + i / NOTES) % 1;
            note.position.set(Math.sin(t * 6 + i * 2) * 0.1 + t * 0.12, t * 0.62, t * 0.12);
            note.scale.setScalar(size * (0.1 + 0.07 * Math.sin(Math.PI * t)));
            materials[i].opacity = strength.current * Math.sin(Math.PI * t);
            note.visible = strength.current > 0;
        });
    });

    return (
        <group position={position}>
            {materials.map((material, i) => (
                <sprite key={i} ref={(sprite) => void (notes.current[i] = sprite)} material={material} visible={false}
                        raycast={ignorePointer}/>
            ))}
        </group>
    );
};
