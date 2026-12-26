import {Vector3} from "three";
import type {StationId} from "../content/menu";
import type {BookId} from "../content/projects";
import {BACK_WALL, LAYOUT, LEFT_WALL, ROOM, type Placement} from "./layout";

export interface Station {
    /** Point the camera looks at. */
    target: Vector3;
    /** Direction from the target to the camera. */
    direction: Vector3;
    /** Size around the target to keep in view, in metres. */
    radius: number;
}

const UP = new Vector3(0, 1, 0);

const inRoom = ({position, rotation}: Placement, x: number, y: number, z: number) =>
    new Vector3(x, y, z).applyAxisAngle(UP, rotation).add(new Vector3(...position));

const direction = (x: number, y: number, z: number) => new Vector3(x, y, z).normalize();

/** A direction given from the object's own point of view, where +z is its front. */
const facing = ({rotation}: Placement, x: number, y: number, z: number) => direction(x, y, z).applyAxisAngle(UP, rotation);

/** Where an open book floats, in the bookshelf's space. See objects/Book.tsx. */
export const BOOK_REACH = 0.62;

/** Where each project's book stands along the shelf. */
export const BOOK_X: Record<BookId, number> = {easyinvoice: -0.42, stockmounts: 0, "gm-platform": 0.42};

const book = (id: BookId): Station => ({
    target: inRoom(LAYOUT.bookshelf, BOOK_X[id], 1.15, BOOK_REACH),
    direction: facing(LAYOUT.bookshelf, 0.05, 0.3, 1),
    radius: 0.29,
});

/** Where the Coinxel island sits along the cabinet. */
export const ISLAND_X = 0.17;

export const STATIONS: Record<StationId, Station> = {
    work: {
        target: inRoom(LAYOUT.desk, 0, 1.04, -0.1),
        direction: facing(LAYOUT.desk, 0.12, 0.36, 1),
        radius: 0.42,
    },
    education: {
        target: new Vector3(-ROOM.size / 2 + 0.05, LEFT_WALL.crest[1], LEFT_WALL.crest[0]),
        direction: direction(1, 0.06, 0.12),
        radius: 0.5,
    },
    coinxel: {
        target: inRoom(LAYOUT.cabinet, ISLAND_X, 0.78, 0),
        direction: facing(LAYOUT.cabinet, 0.55, 0.6, 1),
        radius: 0.36,
    },
    easyinvoice: book("easyinvoice"),
    stockmounts: book("stockmounts"),
    "gm-platform": book("gm-platform"),
    about: {
        target: inRoom(LAYOUT.easel, 0, 1.1, -0.1),
        direction: facing(LAYOUT.easel, 0.12, 0.2, 1),
        radius: 0.72,
    },
    links: {
        target: new Vector3(BACK_WALL.corkboard[0], BACK_WALL.corkboard[1], -ROOM.size / 2 + 0.05),
        direction: direction(0.1, 0.05, 1),
        radius: 0.6,
    },
};
