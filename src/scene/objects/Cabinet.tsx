import {Interactive} from "../Interactive";
import {Model} from "../Model";
import {ISLAND_X} from "../stations";
import {CoinIsland} from "./CoinIsland";
import {Plant} from "./Plants";

const TOP = 0.62;

export const Cabinet = () => (
    <>
        <Model name="lounge" part="cabinet"/>
        <group position={[-0.37, TOP, 0]} scale={0.42}><Plant kind="broad" pot="pale"/></group>
        <Interactive station="coinxel" marker={[ISLAND_X, TOP + 0.52, 0]}>
            <group position={[ISLAND_X, TOP, 0]}><CoinIsland/></group>
        </Interactive>
    </>
);

export const Bin = () => <Model name="extras" part="bin"/>;
