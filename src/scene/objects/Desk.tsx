import {Interactive} from "../Interactive";
import {mat} from "../materials";
import {Model} from "../Model";
import {useModel} from "../models";
import {GrassBlock} from "./GrassBlock";
import {Mug} from "./Mug";

const TOP = 0.75;

const Computer = () => (
    <group position={[0, TOP, -0.12]}>
        <Model name="computer" part="computer"/>
        <mesh position={[0, 0.32, 0.0162]} material={mat.screen}>
            <planeGeometry args={[0.67, 0.387]}/>
        </mesh>
    </group>
);

/** The shade and bulb use shared materials that light up at night; see Lighting.tsx. */
const DeskLamp = () => {
    const parts = useModel("computer");
    return (
        <group position={[-0.68, TOP, -0.12]}>
            <Model name="computer" part="lamp"/>
            <mesh geometry={parts.get("lampShade")!.geometry} material={mat.lampShade}/>
            <mesh geometry={parts.get("lampBulb")!.geometry} material={mat.bulb}/>
        </group>
    );
};

export const Desk = () => (
    <>
        <Model name="desk"/>
        <Interactive station="work" marker={[0, TOP + 0.68, -0.1]}><Computer/></Interactive>
        <DeskLamp/>
        <Mug position={[0.6, TOP, 0.14]}/>
        <GrassBlock position={[0.72, TOP + 0.1, -0.16]}/>
        {/* Pen pot and notebook */}
        <group position-y={TOP}><Model name="computer" part="things"/></group>
    </>
);
