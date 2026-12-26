import {useLayoutEffect, useMemo, useRef, type RefObject} from "react";
import {useFrame} from "@react-three/fiber";
import {
    AdditiveBlending,
    BufferGeometry,
    Matrix4,
    PointsMaterial,
    TubeGeometry,
    Vector3,
    type Group,
    type InstancedMesh,
} from "three";
import {useStudio} from "../store/studio";
import {Box} from "./Box";
import {Egg} from "./Egg";
import {dayNight} from "./dayNight";
import {hangingWire} from "./geometry";
import {Interactive} from "./Interactive";
import {BACK_WALL, LEFT_WALL, ROOM, RUG, WINDOW} from "./layout";
import {LIVE} from "./live";
import {MergeStatic} from "./MergeStatic";
import {mat} from "./materials";
import {Model} from "./Model";
import {useModel} from "./models";
import {Plant} from "./objects/Plants";
import {blockPointer, ignorePointer} from "./pointer";
import {glowTexture} from "./textures";
import WindowView from "./WindowView";

const {size: S, height: H, wall: T} = ROOM;
const PANEL_HEIGHT = 0.92;

type Point = readonly [number, number];

/** Upright boards along the lower wall, with a rail on top. Drawn as one object. */
const Panelling = ({length}: { length: number }) => {
    const boards = useRef<InstancedMesh>(null);
    const count = Math.round(length / 0.14);
    const step = length / count;

    useLayoutEffect(() => {
        const matrix = new Matrix4();
        for (let i = 0; i < count; i++) {
            boards.current?.setMatrixAt(i, matrix.makeTranslation(-length / 2 + step * (i + 0.5), PANEL_HEIGHT / 2, 0.012));
        }
        if (boards.current) boards.current.instanceMatrix.needsUpdate = true;
    }, [count, length, step]);

    return (
        <>
            <instancedMesh ref={boards} args={[undefined, undefined, count]} material={mat.board} receiveShadow
                           frustumCulled={false}>
                <boxGeometry args={[step - 0.012, PANEL_HEIGHT, 0.024]}/>
            </instancedMesh>
            <Box size={[length, 0.05, 0.05]} at={[0, PANEL_HEIGHT + 0.02, 0.025]} material={mat.wood} radius={0.01} cast={false}/>
            <Box size={[length, 0.1, 0.04]} at={[0, 0.05, 0.02]} material={mat.wood} radius={0.01} cast={false}/>
        </>
    );
};

/** Built facing +z, like every wall, with x running left to right. */
const WindowWall = () => {
    const {width, bottom, top} = WINDOW;
    const x = -WINDOW.z;
    const from = -S / 2;
    const left = x - width / 2;
    const right = x + width / 2;
    const middle = (bottom + top) / 2;
    const opening = top - bottom;
    const wall = {material: mat.wall, radius: 0, cast: false};
    const frame = {material: mat.trim, radius: 0.008, cast: false};
    const panes = [1, 2].map((i) => left + (width * i) / 3);

    return (
        <>
            <Box size={[left - from, H, T]} at={[(from + left) / 2, H / 2, -T / 2]} {...wall}/>
            <Box size={[S / 2 - right, H, T]} at={[(right + S / 2) / 2, H / 2, -T / 2]} {...wall}/>
            <Box size={[width, bottom, T]} at={[x, bottom / 2, -T / 2]} {...wall}/>
            <Box size={[width, H - top, T]} at={[x, (H + top) / 2, -T / 2]} {...wall}/>
            <group position-x={(left - S / 2) / 2}><Panelling length={left + S / 2}/></group>
            <group position-x={(right + S / 2) / 2}><Panelling length={S / 2 - right}/></group>

            <group position={[x, middle, -T + 0.01]} userData={LIVE}>
                <Egg onActivate={useStudio.getState().nextView}>
                    <WindowView width={width} height={opening}/>
                </Egg>
            </group>
            <Box size={[width + 0.12, 0.07, 0.07]} at={[x, top + 0.02, 0]} {...frame}/>
            <Box size={[width + 0.12, 0.09, 0.12]} at={[x, bottom - 0.02, 0.01]} {...frame}/>
            <Box size={[0.07, opening, 0.07]} at={[left - 0.02, middle, 0]} {...frame}/>
            <Box size={[0.07, opening, 0.07]} at={[right + 0.02, middle, 0]} {...frame}/>
            {panes.map((px) => <Box key={px} size={[0.04, opening, 0.05]} at={[px, middle, -T / 2]} {...frame}/>)}
            <Box size={[width, 0.032, 0.045]} at={[x, bottom + opening * 0.3, -T / 2]} {...frame}/>

            <group position={[x, 0, 0.1]}><Model name="curtains"/></group>
        </>
    );
};

const Corkboard = ({at}: { at: Point }) => (
    <group position={[at[0], at[1], 0]}><Model name="wall" part="corkboard"/></group>
);

/** The crest is cut out as real shapes, so it stays sharp up close. */
const CrestFrame = ({at}: { at: Point }) => (
    <group position={[at[0], at[1], 0]}>
        <Model name="wall" part="frame"/>
        <mesh geometry={useModel("wall").get("crest")!.geometry} material={mat.crestRed} receiveShadow/>
    </group>
);

/** A clock hand. Its shadow would stay behind as it turns, so it has none. */
const Hand = ({part, z, turn}: { part: "hourHand" | "minuteHand" | "secondHand"; z: number; turn: RefObject<Group | null> }) => {
    const {geometry, material} = useModel("extras").get(part)!;
    return <group ref={turn} userData={LIVE} position-z={z}><mesh geometry={geometry} material={material} receiveShadow/></group>;
};

/** Shows the visitor's own time. */
const Clock = ({at}: { at: Point }) => {
    const hour = useRef<Group>(null);
    const minute = useRef<Group>(null);
    const second = useRef<Group>(null);

    useFrame(() => {
        const now = new Date();
        const seconds = now.getSeconds() + now.getMilliseconds() / 1000;
        const minutes = now.getMinutes() + seconds / 60;
        const turn = (hand: RefObject<Group | null>, share: number) => {
            if (hand.current) hand.current.rotation.z = -share * Math.PI * 2;
        };
        turn(second, seconds / 60);
        turn(minute, minutes / 60);
        turn(hour, (now.getHours() % 12 + minutes / 60) / 12);
    });

    return (
        <group position={[at[0], at[1], 0]}>
            <Model name="extras" part="clock"/>
            <Hand part="hourHand" z={0.0315} turn={hour}/>
            <Hand part="minuteHand" z={0.035} turn={minute}/>
            <Hand part="secondHand" z={0.0385} turn={second}/>
        </group>
    );
};

const WallShelf = ({at}: { at: Point }) => (
    <group position={[at[0], at[1], 0.12]}>
        <Box size={[0.8, 0.035, 0.22]} at={[0, 0, 0]} material={mat.wood} radius={0.008}/>
        {[-0.28, 0.28].map((x) => (
            <Box key={x} size={[0.025, 0.12, 0.16]} at={[x, -0.075, -0.03]} material={mat.darkWood} radius={0.006}/>
        ))}
        <group position={[-0.24, 0.018, 0]} scale={0.42}><Plant kind="trailing" pot="pale"/></group>
        <Box size={[0.045, 0.2, 0.15]} at={[0.02, 0.118, 0]} material={mat.cushion} radius={0.005}/>
        <Box size={[0.035, 0.23, 0.15]} at={[0.062, 0.133, 0]} material={mat.bookBlue} radius={0.005}/>
        <group position={[0.26, 0.018, 0]} scale={0.3}><Plant kind="broad"/></group>
    </group>
);

/** Small bulbs on a wire along the top of both walls. */
const StringLights = () => {
    const bulbs = useRef<InstancedMesh>(null);
    const glowMaterial = useMemo(() => new PointsMaterial({
        map: glowTexture(),
        color: "#ffb452",
        size: 0.42,
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        opacity: 0,
    }), []);
    const {wire, spots, glow} = useMemo(() => {
        const y = H - 0.12;
        const edge = S / 2 - 0.05;
        const curves = [
            hangingWire(new Vector3(-edge, y, edge), new Vector3(-edge, y, -edge), 5, 0.14),
            hangingWire(new Vector3(-edge, y, -edge), new Vector3(edge, y, -edge), 5, 0.14),
        ];
        const spots = curves.flatMap((curve) => curve.getSpacedPoints(20).slice(0, -1));
        // Moved off the wall a little, so the glow is not cut in half by it.
        const glow = new BufferGeometry().setFromPoints(spots.map(({x, y, z}) => new Vector3(x + 0.05, y - 0.035, z + 0.05)));
        return {
            glow,
            spots,
            wire: curves.map((curve) => new TubeGeometry(curve, 160, 0.005, 5)),
        };
    }, []);

    useFrame(() => {
        glowMaterial.opacity = dayNight.mix * 0.75;
    });

    useLayoutEffect(() => {
        const matrix = new Matrix4();
        spots.forEach(({x, y, z}, i) => bulbs.current?.setMatrixAt(i, matrix.makeTranslation(x, y - 0.035, z)));
        if (bulbs.current) bulbs.current.instanceMatrix.needsUpdate = true;
    }, [spots]);

    return (
        <>
            {wire.map((geometry, i) => <mesh key={i} geometry={geometry} material={mat.darkWood}/>)}
            {/* Points have a very wide click area by default, which would cover the wall. */}
            <points geometry={glow} material={glowMaterial} raycast={ignorePointer}/>
            <instancedMesh ref={bulbs} args={[undefined, undefined, spots.length]} material={mat.bulb} frustumCulled={false}>
                <sphereGeometry args={[0.03, 12, 10]}/>
            </instancedMesh>
        </>
    );
};

const Room = () => (
    <group {...blockPointer}>
        <MergeStatic>
        <Box size={[S + T, 0.12, S + T]} at={[-T / 2, -0.061, -T / 2]} material={mat.base} radius={0} cast={false}/>
        <Box size={[S + T + 0.3, 0.22, S + T + 0.3]} at={[-T / 2, -0.23, -T / 2]} material={mat.darkWood} radius={0.06} cast={false}/>
        <mesh rotation-x={-Math.PI / 2} material={mat.floor} receiveShadow>
            <planeGeometry args={[S, S]}/>
        </mesh>
        <group position={[RUG.position[0], 0, RUG.position[2]]}><Model name="rug"/></group>

        {/* Back wall */}
        <group position-z={-S / 2}>
            <Box size={[S + T, H, T]} at={[-T / 2, H / 2, -T / 2]} material={mat.wall} radius={0} cast={false}/>
            <Panelling length={S}/>
            <Interactive station="links" marker={[BACK_WALL.corkboard[0], BACK_WALL.corkboard[1] + 0.45, 0.08]}>
                <Corkboard at={BACK_WALL.corkboard}/>
            </Interactive>
            <WallShelf at={BACK_WALL.shelf}/>
        </group>

        {/* Left wall: local x runs towards the back of the room. */}
        <group position-x={-S / 2} rotation-y={Math.PI / 2}>
            <WindowWall/>
            <Interactive station="education" marker={[-LEFT_WALL.crest[0], LEFT_WALL.crest[1] + 0.5, 0.08]}>
                <CrestFrame at={[-LEFT_WALL.crest[0], LEFT_WALL.crest[1]]}/>
            </Interactive>
            <Clock at={[-LEFT_WALL.clock[0], LEFT_WALL.clock[1]]}/>
        </group>

        <StringLights/>
        </MergeStatic>
    </group>
);

export default Room;
