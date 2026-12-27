import {useEffect, useMemo, useRef} from "react";
import {useFrame, type ThreeEvent} from "@react-three/fiber";
import {useTexture} from "@react-three/drei";
import {
    BackSide,
    FrontSide,
    MathUtils,
    PlaneGeometry,
    type Group,
    type Material,
    type Mesh,
    type MeshStandardMaterial,
} from "three";
import {bookPages, leafCount} from "../../content/pages";
import type {Project} from "../../content/projects";
import {TOUR} from "../../content/tour";
import {useStudio} from "../../store/studio";
import {Interactive} from "../Interactive";
import {LIVE} from "../live";
import {mat} from "../materials";
import {Model} from "../Model";
import {useModel} from "../models";
import {DRAG_LIMIT} from "../pointer";
import {BOOK_REACH} from "../stations";
import {coverTexture, pageTexture} from "../textures";

const W = 0.24;
const H = 0.31;
const PAGE = {w: 0.228, h: 0.296};
const BLOCK = 0.022;
const COLUMNS = 18;

/** A page that curls while it turns. The back gets mirrored picture coordinates so its text reads correctly. */
function leafGeometry(back: boolean) {
    const geometry = new PlaneGeometry(PAGE.w, PAGE.h, COLUMNS, 1);
    if (back) {
        const uv = geometry.getAttribute("uv");
        for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i));
    }
    return geometry;
}

/** Bends a leaf around the spine. angle runs from 0 (lying right) to PI (lying left). */
function bend(geometry: PlaneGeometry, angle: number) {
    const position = geometry.getAttribute("position");
    const step = PAGE.w / COLUMNS;
    let x = 0;
    let z = 0;
    for (let column = 0; column <= COLUMNS; column++) {
        position.setX(column, x);
        position.setX(column + COLUMNS + 1, x);
        position.setZ(column, z);
        position.setZ(column + COLUMNS + 1, z);
        // The outer edge trails behind while the page is in the air.
        const local = angle - Math.sin(angle) * 1.1 * (column / COLUMNS - 0.25);
        x += Math.cos(local) * step;
        z += Math.sin(local) * step;
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
}

const Leaf = ({owner, index, count, front, back}: { owner: Project["id"]; index: number; count: number; front: Material; back: Material }) => {
    const [frontGeometry, backGeometry] = useMemo(() => [leafGeometry(false), leafGeometry(true)], []);
    const group = useRef<Group>(null);
    const angle = useRef(-1);

    useFrame((_, delta) => {
        const {focus, bookLeaf} = useStudio.getState();
        const turned = focus === owner && bookLeaf > index;
        const goal = turned ? Math.PI * 0.985 : 0;
        if (Math.abs(angle.current - goal) < 0.0005) return;
        angle.current = angle.current < 0 ? goal : MathUtils.damp(angle.current, goal, 5, Math.min(delta, 0.05));
        bend(frontGeometry, angle.current);
        bend(backGeometry, angle.current);
        // Keep the stack in order on both sides.
        if (group.current) group.current.position.z = BLOCK + 0.0045 + (turned ? index : count - index) * 0.0008;
    });

    return (
        <group ref={group}>
            <mesh geometry={frontGeometry} material={front}/>
            <mesh geometry={backGeometry} material={back}/>
        </group>
    );
};

/** A project's book. It slides off the shelf, opens, and its pages can be turned. */
export const ProjectBook = ({project, x, material}: { project: Project; x: number; material: MeshStandardMaterial }) => {
    const {image} = useTexture(project.image) as { image: HTMLImageElement };
    const book = useRef<Group>(null);
    const cover = useRef<Group>(null);
    const spine = useRef<Group>(null);
    const parts = useModel("joinery");
    /** The cloth is white in the model, and takes on this book's colour. */
    const cloth = useMemo(() => {
        const copy = (parts.get("bookCover")!.material as MeshStandardMaterial).clone();
        copy.color.copy(material.color);
        return copy;
    }, [parts, material]);
    /** Pages that cannot be seen while the book is shut, and so need not be drawn. */
    const inside = useRef<Group>(null);
    const insideCover = useRef<Mesh>(null);
    const out = useRef(0);
    const open = useRef(0);
    const isOpen = useStudio((s) => s.focus === project.id);
    const tourStep = useStudio((s) => s.tourStep);
    const paused = useStudio((s) => s.tourPaused);
    const leaves = leafCount(project);

    const coverMap = useMemo(
        () => coverTexture(project, image),
        [project, image],
    );
    /** One material per page. Backs of leaves are drawn on the reverse side. */
    const pages = useMemo(() => {
        const list = bookPages(project);
        return list.map((page, i) => {
            const isBack = i % 2 === 0 && i > 0;
            const pageMaterial = mat.paper.clone();
            pageMaterial.map = pageTexture(project, page, image, i % 2 ? "right" : "left");
            pageMaterial.side = isBack ? BackSide : FrontSide;
            return pageMaterial;
        });
    }, [project, image]);

    // The tour turns the pages by itself.
    useEffect(() => {
        if (!isOpen || tourStep === null || paused) return;
        const pause = TOUR[tourStep].duration / (leaves + 1);
        const timers = Array.from({length: leaves}, (_, i) =>
            setTimeout(() => useStudio.getState().setBookLeaf(i + 1), pause * (i + 1)));
        return () => timers.forEach(clearTimeout);
    }, [isOpen, tourStep, paused, leaves]);

    useFrame((_, delta) => {
        if (!book.current || !cover.current) return;
        const dt = Math.min(delta, 0.05);
        const settled = isOpen ? out.current > 0.999 && open.current > 0.999 : out.current < 0.001 && open.current < 0.001;
        if (inside.current) inside.current.visible = isOpen || open.current > 0.002;
        if (insideCover.current) insideCover.current.visible = isOpen || open.current > 0.002;
        if (settled) return;
        // Out first and then open; on the way back, close first and then in.
        out.current = MathUtils.damp(out.current, isOpen || open.current > 0.35 ? 1 : 0, 5, dt);
        open.current = MathUtils.damp(open.current, isOpen && out.current > 0.55 ? 1 : 0, 4.5, dt);
        const o = out.current;
        const c = open.current;
        book.current.position.set(x - W / 2 + c * (W / 2), 1 + o * 0.01, 0.04 + o * (BOOK_REACH - 0.04));
        book.current.rotation.x = -0.16 - o * 0.12;
        cover.current.rotation.y = -Math.PI * c;
        cover.current.position.z = BLOCK + 0.0085 - c * (BLOCK + 0.006);
        // The spine folds flat behind the open cover
        if (spine.current) spine.current.rotation.y = -Math.PI / 2 * c;
    });

    const turnPage = (e: ThreeEvent<MouseEvent>) => {
        const {focus, bookLeaf, setBookLeaf, setTourPaused, tourStep: touring} = useStudio.getState();
        if (focus !== project.id || !book.current) return;
        e.stopPropagation();
        if (e.delta > DRAG_LIMIT) return;
        const forward = book.current.worldToLocal(e.point.clone()).x > 0;
        setBookLeaf(MathUtils.clamp(bookLeaf + (forward ? 1 : -1), 0, leaves));
        if (touring !== null) setTourPaused(true);
    };

    return (
        <Interactive station={project.id} marker={[x, 1.34, 0.2]}>
            {/* The origin is at the bottom of the spine. */}
            <group
                ref={book}
                userData={LIVE}
                position={[x - W / 2, 1, 0.04]}
                rotation-x={-0.16}
                onClick={turnPage}
                onPointerOver={() => useStudio.getState().focus === project.id && useStudio.getState().setOverEgg(true)}
                onPointerOut={() => useStudio.getState().setOverEgg(false)}
            >
                <group position-y={H / 2}>
                    <mesh geometry={parts.get("bookBack")!.geometry} material={cloth} castShadow receiveShadow/>
                    <Model name="joinery" part="bookPages"/>
                    <group ref={spine}>
                        <mesh geometry={parts.get("bookSpine")!.geometry} material={cloth} castShadow receiveShadow/>
                        <Model name="joinery" part="bookBands"/>
                    </group>
                    <group ref={inside}>
                    <mesh position={[PAGE.w / 2, 0, BLOCK + 0.0036]} material={pages[pages.length - 1]}>
                        <planeGeometry args={[PAGE.w, PAGE.h]}/>
                    </mesh>
                    {Array.from({length: leaves}, (_, i) => (
                        <Leaf key={i} owner={project.id} index={i} count={leaves} front={pages[1 + i * 2]} back={pages[2 + i * 2]}/>
                    ))}
                    </group>
                    <group ref={cover} position-z={BLOCK + 0.0085}>
                        <mesh geometry={parts.get("bookCover")!.geometry} material={cloth} castShadow receiveShadow/>
                        <mesh position={[W / 2, 0, 0.0028]}>
                            <planeGeometry args={[W - 0.004, H - 0.004]}/>
                            <meshStandardMaterial map={coverMap} transparent roughness={0.5}/>
                        </mesh>
                        <mesh ref={insideCover} position={[PAGE.w / 2, 0, -0.0028]} rotation-y={Math.PI} material={pages[0]}>
                            <planeGeometry args={[PAGE.w, PAGE.h]}/>
                        </mesh>
                    </group>
                </group>
            </group>
        </Interactive>
    );
};
