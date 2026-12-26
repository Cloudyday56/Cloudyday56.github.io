import {mat} from "../materials";
import {Model} from "../Model";
import {useModel} from "../models";
import {PingPong} from "./PingPong";

export const SideTable = () => (
    <>
        <Model name="lounge" part="sideTable"/>
        <group position={[0.02, 0.4375, 0]} rotation-y={0.75}><PingPong/></group>
    </>
);

export const BookPile = () => <Model name="extras" part="bookPile"/>;

/** The shade and bulb use shared materials that light up at night; see Lighting.tsx. */
export const FloorLamp = () => {
    const parts = useModel("lounge");
    return (
        <>
            <Model name="lounge" part="lamp"/>
            <mesh geometry={parts.get("shade")!.geometry} material={mat.lampShade} castShadow/>
            <mesh geometry={parts.get("bulb")!.geometry} material={mat.bulb}/>
        </>
    );
};
