import {Vector3} from "three";
import type {StationId} from "../content/menu";
import {BACK_WALL, LAYOUT, LEFT_WALL, ROOM, type Placement} from "./layout";

export interface Station {
    /** Point the camera looks at. */
    target: Vector3;
    /** Direction from the target to the camera. */
    direction: Vector3;
    /** Size around the target to keep in view, in metres. */
    radius: number;
}

const inRoom = ({position, rotation}: Placement, x: number, y: number, z: number) =>
    new Vector3(x, y, z).applyAxisAngle(new Vector3(0, 1, 0), rotation).add(new Vector3(...position));

const direction = (x: number, y: number, z: number) => new Vector3(x, y, z).normalize();

export const STATIONS: Record<StationId, Station> = {
    about: {
        target: inRoom(LAYOUT.desk, 0, 1.04, -0.1),
        direction: direction(0.12, 0.36, 1),
        radius: 0.42,
    },
    education: {
        target: new Vector3(-ROOM.size / 2 + 0.05, LEFT_WALL.crest[1], LEFT_WALL.crest[0]),
        direction: direction(1, 0.06, 0.12),
        radius: 0.5,
    },
    stockmounts: {
        target: inRoom(LAYOUT.bookshelf, -0.32, 1.16, 0.05),
        direction: direction(1, 0.12, 0.12),
        radius: 0.28,
    },
    "gm-platform": {
        target: inRoom(LAYOUT.bookshelf, 0.3, 1.16, 0.05),
        direction: direction(1, 0.12, 0.12),
        radius: 0.28,
    },
    console: {
        target: inRoom(LAYOUT.sideTable, 0, 0.47, 0.02),
        direction: direction(0.45, 1, 0.8),
        radius: 0.24,
    },
    guitar: {
        target: inRoom(LAYOUT.guitar, 0, 0.72, 0),
        direction: direction(1, 0.2, 0.35),
        radius: 0.78,
    },
    links: {
        target: new Vector3(BACK_WALL.corkboard[0], BACK_WALL.corkboard[1], -ROOM.size / 2 + 0.05),
        direction: direction(0.1, 0.05, 1),
        radius: 0.6,
    },
};
