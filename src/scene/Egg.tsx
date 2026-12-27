import {useEffect, useRef, useState, type ReactNode} from "react";
import {MeshBasicMaterial, type Group} from "three";
import {useStudio} from "../store/studio";
import {LIVE} from "./live";
import {DRAG_LIMIT, isShown} from "./pointer";
import {useGlow} from "./useGlow";

const isTouch = window.matchMedia("(pointer: coarse)").matches;
/** Not drawn, but still clickable. */
const hitMaterial = new MeshBasicMaterial({visible: false});

interface EggProps {
    onActivate: () => void;
    /** Centre and radius of extra click area, for objects too small to hit easily. */
    hit?: { at: [number, number, number]; radius: number };
    /** Gives no hint that it can be clicked: no glow and no pointer. */
    secret?: boolean;
    children: ReactNode;
}

/** A small surprise: reacts to a click without opening a panel, also while zoomed in. */
export const Egg = ({onActivate, hit, secret, children}: EggProps) => {
    const object = useRef<Group>(null);
    const [hovered, setHovered] = useState(false);
    const {setOverEgg} = useStudio.getState();
    useGlow(object, hovered);

    useEffect(() => {
        if (!hovered) return;
        setOverEgg(true);
        return () => setOverEgg(false);
    }, [hovered, setOverEgg]);

    return (
        <group
            userData={LIVE}
            onClick={(e) => {
                if (!isShown(e.object)) return;
                e.stopPropagation();
                if (e.delta <= DRAG_LIMIT) onActivate();
            }}
            onPointerOver={(e) => {
                if (!isShown(e.object)) return;
                e.stopPropagation();
                if (e.pointerType === "mouse" && !secret) setHovered(true);
            }}
            onPointerOut={() => setHovered(false)}
        >
            <group ref={object}>{children}</group>
            {hit && (
                <mesh position={hit.at} material={hitMaterial}>
                    <sphereGeometry args={[hit.radius * (isTouch ? 1.6 : 1), 8, 6]}/>
                </mesh>
            )}
        </group>
    );
};
