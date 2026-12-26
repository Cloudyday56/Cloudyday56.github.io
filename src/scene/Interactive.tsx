import {useEffect, useMemo, useRef, type ReactNode} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {
    CanvasTexture,
    Color,
    MathUtils,
    Mesh,
    MeshBasicMaterial,
    MeshStandardMaterial,
    SRGBColorSpace,
    SpriteMaterial,
    type Group,
    type Material,
    type Sprite,
} from "three";
import type {StationId} from "../content/menu";
import {useStudio} from "../store/studio";
import {LIVE} from "./live";
import {MergeStatic} from "./MergeStatic";
import {isShown} from "./pointer";

/** Pointer travel, in pixels, above which a press counts as a drag. */
const DRAG_LIMIT = 6;
/** Fingers need bigger targets than a mouse does. */
const isTouch = window.matchMedia("(pointer: coarse)").matches;
const DOT_SIZE = isTouch ? 0.32 : 0.23;
const TAP_RADIUS = isTouch ? 0.3 : 0.16;
/** Not drawn, but still clickable. */
const tapMaterial = new MeshBasicMaterial({visible: false});
const GLOW = new Color("#ffb45a");

const glowing = new WeakMap<Material, Material>();

/** Materials are shared across the room, so a hovered object gets brighter copies. */
function glow(material: Material) {
    if (!(material instanceof MeshStandardMaterial)) return material;
    let copy = glowing.get(material) as MeshStandardMaterial | undefined;
    if (!copy) {
        copy = material.clone();
        glowing.set(material, copy);
    }
    const lit = material.emissiveIntensity > 0 && material.emissive.getHex() !== 0;
    copy.emissive.copy(lit ? material.emissive : GLOW);
    copy.emissiveIntensity = lit ? material.emissiveIntensity + 0.3 : 0.22;
    return copy;
}

let markerMaterial: SpriteMaterial | undefined;

function getMarkerMaterial() {
    if (markerMaterial) return markerMaterial;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 64;
    const ctx = canvas.getContext("2d")!;
    const disc = (radius: number, color: string) => {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(32, 32, radius, 0, Math.PI * 2);
        ctx.fill();
    };
    disc(30, "rgba(217, 142, 50, 0.45)");
    disc(20, "#fff6e6");
    disc(10, "#d98e32");
    const map = new CanvasTexture(canvas);
    map.colorSpace = SRGBColorSpace;
    markerMaterial = new SpriteMaterial({map, transparent: true, depthWrite: false, toneMapped: false});
    return markerMaterial;
}

interface InteractiveProps {
    station: StationId;
    /** Where the floating dot sits, in the parent's space. */
    marker: [number, number, number];
    children: ReactNode;
}

/** Makes an object clickable, with a hover glow and a dot that shows it can be opened. */
export const Interactive = ({station, marker, children}: InteractiveProps) => {
    const object = useRef<Group>(null);
    const dot = useRef<Sprite>(null);
    const material = useMemo(getMarkerMaterial, []);
    const hovered = useStudio((s) => s.hovered === station && s.focus === null);
    const {open, setHovered} = useStudio.getState();

    useEffect(() => {
        if (!hovered || !object.current) return;
        const originals = new Map<Mesh, Mesh["material"]>();
        object.current.traverse((child) => {
            if (!(child instanceof Mesh)) return;
            originals.set(child, child.material);
            child.material = Array.isArray(child.material) ? child.material.map(glow) : glow(child.material);
        });
        return () => originals.forEach((original, mesh) => (mesh.material = original));
    }, [hovered]);

    useFrame(({clock}, delta) => {
        if (!dot.current) return;
        const focused = useStudio.getState().focus !== null;
        const goal = focused ? 0 : (hovered ? DOT_SIZE * 1.3 : DOT_SIZE) + Math.sin(clock.elapsedTime * 2.5) * 0.012;
        const size = MathUtils.damp(dot.current.scale.x, goal, 10, delta);
        dot.current.scale.setScalar(size);
        dot.current.visible = size > 0.01;
    });

    return (
        <group
            userData={LIVE}
            onClick={(e) => {
                if (!isShown(e.object)) return;
                e.stopPropagation();
                if (e.delta <= DRAG_LIMIT && useStudio.getState().focus === null) open(station);
            }}
            onPointerOver={(e) => {
                if (!isShown(e.object)) return;
                e.stopPropagation();
                if (e.pointerType === "mouse") setHovered(station);
            }}
            onPointerOut={() => {
                if (useStudio.getState().hovered === station) setHovered(null);
            }}
        >
            <group ref={object}><MergeStatic>{children}</MergeStatic></group>
            <sprite ref={dot} position={marker} scale={DOT_SIZE} material={material}/>
            <mesh position={marker} material={tapMaterial}>
                <sphereGeometry args={[TAP_RADIUS, 8, 6]}/>
            </mesh>
        </group>
    );
};

/** Pointer over clickable objects, grab hand everywhere else. */
export const CanvasCursor = () => {
    const canvas = useThree((s) => s.gl.domElement);
    const hovered = useStudio((s) => s.hovered);
    const focus = useStudio((s) => s.focus);

    useEffect(() => {
        canvas.style.cursor = focus ? "default" : hovered ? "pointer" : "grab";
    }, [canvas, hovered, focus]);

    return null;
};
