import type {ReactNode} from "react";
import {Interactive} from "./Interactive";
import {LAYOUT} from "./layout";
import {MergeStatic} from "./MergeStatic";
import {Bookshelf} from "./objects/Bookshelf";
import {Bin, Cabinet} from "./objects/Cabinet";
import {Chair, Desk} from "./objects/Desk";
import {Guitar} from "./objects/Guitar";
import {Basket, Beanbag, BookPile, FloorLamp, Pouf, SideTable} from "./objects/Lounge";
import {PcTable} from "./objects/Pc";
import {Plant} from "./objects/Plants";
import {blockPointer} from "./pointer";

const Place = ({at, scale = 1, children}: { at: keyof typeof LAYOUT; scale?: number; children: ReactNode }) => (
    <group position={LAYOUT[at].position} rotation-y={LAYOUT[at].rotation} scale={scale}>
        {children}
    </group>
);

const Furniture = () => (
    <group {...blockPointer}>
        <MergeStatic>
        <Place at="cabinet"><Cabinet/></Place>
        <Place at="bin"><Bin/></Place>
        <Place at="desk"><Desk/></Place>
        <Place at="chair"><Chair/></Place>
        <Place at="pcTable"><PcTable/></Place>
        <Place at="bookshelf"><Bookshelf/></Place>
        <Place at="guitar">
            <Interactive station="guitar" marker={[0, 1.48, -0.1]}>
                <group scale={1.25}><Guitar/></group>
            </Interactive>
        </Place>
        <Place at="basket"><Basket/></Place>
        <Place at="beanbag"><Beanbag/></Place>
        <Place at="floorLamp"><FloorLamp/></Place>
        <Place at="sideTable"><SideTable/></Place>
        <Place at="pouf"><Pouf/></Place>
        <Place at="bookPile"><BookPile/></Place>
        <Place at="tallPlant"><Plant kind="tall"/></Place>
        <Place at="cornerPlant" scale={0.95}><Plant kind="broad"/></Place>
        </MergeStatic>
    </group>
);

export default Furniture;
