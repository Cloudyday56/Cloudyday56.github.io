import {useMemo} from "react";
import {foliage, type LeafSpec} from "../geometry";
import {mat} from "../materials";
import {seeded} from "../textures";

type Kind = "tall" | "broad" | "grass" | "trailing";

const POT = 0.32;

/** Two groups of leaves in different greens. */
function leaves(kind: Kind): [LeafSpec[], LeafSpec[]] {
    const random = seeded({tall: 11, broad: 23, grass: 37, trailing: 51}[kind]);
    const count = {tall: 22, broad: 20, grass: 34, trailing: 30}[kind];
    const specs = Array.from({length: count}, (_, i): LeafSpec => {
        const turn = i * 2.4;
        const t = i / count;
        switch (kind) {
            case "tall":
                // Leaves climb a stem, large and open at the bottom
                return {at: [0, POT + 0.12 + t * 0.85, 0], turn, lean: 0.95 - t * 0.65, length: 0.62 - t * 0.18, width: 0.2 - t * 0.05, droop: 1.1 - t * 0.4};
            case "broad":
                return {at: [0, POT, 0], turn, lean: 0.15 + (1 - t) * 0.75, length: 0.42 + random() * 0.24, width: 0.2, droop: 0.7 + random() * 0.4};
            case "grass":
                return {at: [0, POT, 0], turn, lean: 0.05 + random() * 0.45, length: 0.45 + random() * 0.35, width: 0.055, droop: 0.4 + random() * 0.7};
            case "trailing": {
                const down = t < 0.45 ? 0 : (t - 0.45) * 1.5;
                const angle = Math.floor(i % 5) * 1.25;
                const out = down ? 0.2 : 0.08;
                return {at: [Math.sin(angle) * out, POT - down, Math.cos(angle) * out], turn: angle + (random() - 0.5), lean: down ? 1.9 : 0.7, length: 0.24, width: 0.15, droop: 0.5};
            }
        }
    });
    return [specs.filter((_, i) => i % 3 !== 0), specs.filter((_, i) => i % 3 === 0)];
}

/** About 1.6 m high for "tall" and 1 m for the others at scale 1. */
export const Plant = ({kind, pot = "clay"}: { kind: Kind; pot?: "clay" | "pale" }) => {
    const [light, dark] = useMemo(() => leaves(kind).map(foliage), [kind]);
    const potMaterial = pot === "clay" ? mat.pot : mat.potPale;

    return (
        <>
            <mesh position-y={POT / 2} material={potMaterial} castShadow receiveShadow>
                <cylinderGeometry args={[0.2, 0.145, POT, 28]}/>
            </mesh>
            <mesh position-y={POT - 0.02} material={potMaterial} castShadow>
                <cylinderGeometry args={[0.215, 0.21, 0.06, 28]}/>
            </mesh>
            <mesh position-y={POT + 0.0105} rotation-x={-Math.PI / 2} material={mat.soil}>
                <circleGeometry args={[0.19, 24]}/>
            </mesh>
            {kind === "tall" && (
                <mesh position-y={POT + 0.48} material={mat.leafDark} castShadow>
                    <cylinderGeometry args={[0.014, 0.022, 0.98, 8]}/>
                </mesh>
            )}
            <mesh geometry={light} material={mat.leaf} castShadow receiveShadow/>
            <mesh geometry={dark} material={mat.leafDark} castShadow receiveShadow/>
        </>
    );
};
