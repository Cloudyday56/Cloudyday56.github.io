import type {ReactNode} from "react";
import {isGuitarPlaying, playGuitar} from "../audio/music";
import {Egg} from "./Egg";
import {LAYOUT} from "./layout";
import {MergeStatic} from "./MergeStatic";
import {Model} from "./Model";
import {Bookshelf} from "./objects/Bookshelf";
import {Bin, Cabinet} from "./objects/Cabinet";
import {Chair} from "./objects/Chair";
import {Desk} from "./objects/Desk";
import {Easel} from "./objects/Easel";
import {BookPile, FloorLamp, SideTable} from "./objects/Lounge";
import {MusicNotes} from "./objects/MusicNotes";
import {PcTable} from "./objects/Pc";
import {SwayingPlant} from "./objects/Plants";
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
        <Place at="easel"><Easel/></Place>
        <Place at="guitar" scale={1.25}>
            <Egg onActivate={playGuitar}><MergeStatic><Model name="guitar"/></MergeStatic></Egg>
            <MusicNotes playing={isGuitarPlaying} position={[0, 0.5, 0.2]} tone="light" size={0.65}/>
        </Place>
        <Place at="basket"><Model name="lounge" part="basket"/></Place>
        <Place at="beanbag"><Model name="beanbag"/></Place>
        <Place at="floorLamp"><FloorLamp/></Place>
        <Place at="sideTable"><SideTable/></Place>
        <Place at="pouf"><Model name="lounge" part="pouf"/></Place>
        <Place at="bookPile"><BookPile/></Place>
        <Place at="tallPlant" scale={0.92}><SwayingPlant kind="tall"/></Place>
        <Place at="cornerPlant" scale={0.8}><SwayingPlant kind="broad" bend={2}/></Place>
        </MergeStatic>
    </group>
);

export default Furniture;
