import {mat} from "../materials";
import {useModel} from "../models";

/** Part names in plants.glb. */
const SPECIES = {tall: "fig", broad: "monstera", grass: "snake", trailing: "pothos"};

/** About 1.6 m high for "tall" and 1 m for the others at scale 1. */
export const Plant = ({kind, pot = "clay"}: { kind: keyof typeof SPECIES; pot?: "clay" | "pale" }) => {
    const parts = useModel("plants");
    const leaves = parts.get(SPECIES[kind])!;

    return (
        <>
            <mesh geometry={parts.get("pot")!.geometry} material={pot === "clay" ? mat.pot : mat.potPale} castShadow receiveShadow/>
            <mesh geometry={parts.get("soil")!.geometry} material={mat.soil} receiveShadow/>
            <mesh geometry={leaves.geometry} material={leaves.material} castShadow receiveShadow/>
        </>
    );
};
