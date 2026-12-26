import {useLayoutEffect, useMemo, useRef} from "react";
import {useFrame} from "@react-three/fiber";
import {useTexture} from "@react-three/drei";
import {
    AdditiveBlending,
    BufferGeometry,
    Matrix4,
    PlaneGeometry,
    PointsMaterial,
    SRGBColorSpace,
    TubeGeometry,
    Vector3,
    type Group,
    type InstancedMesh,
} from "three";
import {useStudio} from "../store/studio";
import {links} from "../content/links";
import {profile} from "../content/profile";
import {Box} from "./Box";
import {Egg} from "./Egg";
import {dayNight} from "./dayNight";
import {hangingWire} from "./geometry";
import {Interactive} from "./Interactive";
import {LEFT_WALL, ROOM, RUG, WINDOW} from "./layout";
import {LIVE} from "./live";
import {MergeStatic} from "./MergeStatic";
import {mat} from "./materials";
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

const Curtain = ({width}: { width: number }) => {
    const geometry = useMemo(() => {
        const g = new PlaneGeometry(width, WINDOW.top + 0.1, 40, 1);
        const p = g.getAttribute("position");
        for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin((p.getX(i) / width) * Math.PI * 9) * 0.028);
        g.computeVertexNormals();
        return g;
    }, [width]);
    return <mesh geometry={geometry} material={mat.curtain} castShadow receiveShadow/>;
};

const WindowWall = () => {
    const {x, width, bottom, top} = WINDOW;
    const from = -S / 2 - T;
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

            <mesh position={[x, top + 0.13, 0.1]} rotation-z={Math.PI / 2} material={mat.brass}>
                <cylinderGeometry args={[0.012, 0.012, width + 0.5, 10]}/>
            </mesh>
            <group position={[left + 0.02, top / 2 + 0.07, 0.1]}><Curtain width={0.4}/></group>
            <group position={[right - 0.02, top / 2 + 0.07, 0.1]}><Curtain width={0.4}/></group>
        </>
    );
};

const Icon = ({src}: { src: string }) => {
    const map = useTexture(src, (t) => {
        t.colorSpace = SRGBColorSpace;
    });
    return (
        <mesh position-z={0.007}>
            <planeGeometry args={[0.2, 0.2]}/>
            <meshBasicMaterial map={map} transparent/>
        </mesh>
    );
};

const Corkboard = ({at}: { at: Point }) => (
    <group position={[at[0], at[1], 0]}>
        <Box size={[1.02, 0.66, 0.04]} at={[0, 0, 0.02]} material={mat.wood} radius={0.012}/>
        <Box size={[0.93, 0.57, 0.02]} at={[0, 0, 0.036]} material={mat.cork} radius={0} cast={false}/>
        {links.map(({label, icon}, i) => (
            <group key={label} position={[i * 0.43 - 0.215, i ? -0.03 : 0.02, 0.052]} rotation-z={i ? -0.05 : 0.06}>
                <Box size={[0.36, 0.4, 0.008]} at={[0, 0, 0]} material={mat.paper} radius={0}/>
                <Box size={[0.3, 0.3, 0.01]} at={[0, 0.02, 0.001]} material={mat.charcoal} radius={0} cast={false}/>
                <group position-y={0.02}><Icon src={icon}/></group>
                <mesh position={[0, 0.18, 0.018]} material={i ? mat.brass : mat.rubber} castShadow>
                    <sphereGeometry args={[0.014, 14, 10]}/>
                </mesh>
            </group>
        ))}
    </group>
);

const CrestFrame = ({at}: { at: Point }) => {
    const map = useTexture(profile.education.crest, (t) => {
        t.colorSpace = SRGBColorSpace;
    });
    return (
        <group position={[at[0], at[1], 0]}>
            <Box size={[0.72, 0.6, 0.045]} at={[0, 0, 0.022]} material={mat.darkWood} radius={0.012}/>
            <Box size={[0.62, 0.5, 0.01]} at={[0, 0, 0.043]} material={mat.paper} radius={0} cast={false}/>
            <mesh position-z={0.05}>
                <planeGeometry args={[0.5, 0.375]}/>
                <meshStandardMaterial map={map} transparent roughness={0.9}/>
            </mesh>
        </group>
    );
};

/** Shows the visitor's own time. */
const Clock = ({at}: { at: Point }) => {
    const hour = useRef<Group>(null);
    const minute = useRef<Group>(null);

    useFrame(() => {
        const now = new Date();
        const minutes = now.getMinutes() + now.getSeconds() / 60;
        if (minute.current) minute.current.rotation.z = -(minutes / 60) * Math.PI * 2;
        if (hour.current) hour.current.rotation.z = -((now.getHours() % 12 + minutes / 60) / 12) * Math.PI * 2;
    });

    return (
        <group position={[at[0], at[1], 0]}>
            <mesh rotation-x={Math.PI / 2} position-z={0.02} material={mat.wood} castShadow>
                <cylinderGeometry args={[0.2, 0.2, 0.04, 40]}/>
            </mesh>
            <mesh position-z={0.042} material={mat.clock}>
                <circleGeometry args={[0.175, 40]}/>
            </mesh>
            <group ref={hour} userData={LIVE} position-z={0.046}>
                <Box size={[0.014, 0.09, 0.004]} at={[0, 0.04, 0]} material={mat.charcoal} radius={0} cast={false}/>
            </group>
            <group ref={minute} userData={LIVE} position-z={0.05}>
                <Box size={[0.009, 0.135, 0.004]} at={[0, 0.062, 0]} material={mat.charcoal} radius={0} cast={false}/>
            </group>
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
        <mesh position={[RUG.position[0], 0.012, RUG.position[2]]} material={[mat.cushion, mat.rug, mat.rug]} receiveShadow>
            <cylinderGeometry args={[RUG.radius, RUG.radius, 0.024, 64]}/>
        </mesh>

        {/* Back wall */}
        <group position-z={-S / 2}>
            <WindowWall/>
        </group>

        {/* Left wall: local x runs towards the back of the room. */}
        <group position-x={-S / 2} rotation-y={Math.PI / 2}>
            <Box size={[S, H, T]} at={[0, H / 2, -T / 2]} material={mat.wall} radius={0} cast={false}/>
            <Panelling length={S}/>
            <Interactive station="education" marker={[-LEFT_WALL.crest[0], LEFT_WALL.crest[1] + 0.42, 0.08]}>
                <CrestFrame at={[-LEFT_WALL.crest[0], LEFT_WALL.crest[1]]}/>
            </Interactive>
            <Interactive station="links" marker={[-LEFT_WALL.corkboard[0], LEFT_WALL.corkboard[1] + 0.45, 0.08]}>
                <Corkboard at={[-LEFT_WALL.corkboard[0], LEFT_WALL.corkboard[1]]}/>
            </Interactive>
            <Clock at={[-LEFT_WALL.clock[0], LEFT_WALL.clock[1]]}/>
            <WallShelf at={[-LEFT_WALL.shelf[0], LEFT_WALL.shelf[1]]}/>
        </group>

        <StringLights/>
        </MergeStatic>
    </group>
);

export default Room;
