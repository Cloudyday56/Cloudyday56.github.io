import type {MeshStandardMaterial} from "three";
import {isBook, projects, type BookId} from "../../content/projects";
import {mat} from "../materials";
import {Model} from "../Model";
import {BOOK_X} from "../stations";
import {ProjectBook} from "./Book";
import {BookPile} from "./Lounge";
import {Plant} from "./Plants";
import {Speaker} from "./Speaker";

/** Height of the top and of each shelf in bookshelf.glb. */
const H = 1.9;
const SHELVES = [0.08, 0.53, 0.98, 1.43];

const COVERS: Record<BookId, MeshStandardMaterial> = {
    easyinvoice: mat.bookGreen,
    stockmounts: mat.bookBlue,
    "gm-platform": mat.bookRed,
};

export const Bookshelf = () => (
    <>
        <Model name="bookshelf"/>
        {projects.filter(isBook).map((project) => (
            <ProjectBook key={project.id} project={project} x={BOOK_X[project.id]} material={COVERS[project.id]}/>
        ))}
        <group position={[0.11, SHELVES[1] + 0.018, 0.02]} scale={0.33}><Plant kind="grass"/></group>
        <group position={[-0.14, SHELVES[3] + 0.018, 0.02]} scale={0.34}><Plant kind="broad" pot="pale"/></group>
        <group position={[-0.42, H, 0]} scale={0.5}><Plant kind="trailing"/></group>
        <group position={[0.06, H, 0.02]}><BookPile/></group>
        <Speaker position={[0.48, H, 0.02]}/>
    </>
);
