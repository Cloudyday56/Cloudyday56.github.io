/**
 * Room plan, in metres. The floor is square and centred on 0. x runs left to
 * right, z runs from the back wall (-) to the open front (+), y = 0 is the floor.
 * Move furniture by editing the positions here.
 */
export const ROOM = {size: 5.6, height: 2.8, wall: 0.14};
const HALF = ROOM.size / 2;

export interface Placement {
    position: [number, number, number];
    /** Rotation around y. Objects are modelled facing +z. */
    rotation: number;
    /** Floor space used, as [x size, z size] after rotation. */
    footprint: [number, number];
}

const FACING_RIGHT = Math.PI / 2;

export const LAYOUT = {
    // Back wall
    floorLamp: {position: [-HALF + 0.38, 0, -HALF + 0.38], rotation: 0, footprint: [0.46, 0.46]},
    cabinet: {position: [-1.3, 0, -HALF + 0.24], rotation: 0, footprint: [1, 0.42]},
    bin: {position: [-0.42, 0, -HALF + 0.3], rotation: 0, footprint: [0.3, 0.3]},
    desk: {position: [0.75, 0, -HALF + 0.42], rotation: 0, footprint: [1.8, 0.75]},
    chair: {position: [0.95, 0, -1.55], rotation: Math.PI + 0.4, footprint: [0.6, 0.6]},
    tallPlant: {position: [2.32, 0, -2.3], rotation: 0, footprint: [0.6, 0.6]},

    // Left wall
    bookshelf: {position: [-HALF + 0.2, 0, -1.25], rotation: FACING_RIGHT, footprint: [0.36, 1.5]},
    // Drawn a little over life size so it reads from the panorama.
    guitar: {position: [-HALF + 0.44, 0, 0.2], rotation: FACING_RIGHT - 0.2, footprint: [0.62, 0.68]},
    basket: {position: [-HALF + 0.36, 0, 1.2], rotation: 0.3, footprint: [0.5, 0.5]},
    cornerPlant: {position: [-HALF + 0.42, 0, 2.2], rotation: 1.2, footprint: [0.6, 0.6]},

    // Lounge corner
    beanbag: {position: [1.75, 0, 0.55], rotation: -0.5, footprint: [1.15, 1.15]},
    sideTable: {position: [0.75, 0, 1.05], rotation: 0.4, footprint: [0.6, 0.6]},
    pouf: {position: [1.45, 0, 1.85], rotation: 0.2, footprint: [0.55, 0.55]},
    bookPile: {position: [2.42, 0, 1.35], rotation: 0.35, footprint: [0.35, 0.3]},
} satisfies Record<string, Placement>;

export const RUG = {position: [1.4, 0, 0.95] as const, radius: 1.25};

/** Things on the back wall: x and height of their centre. */
export const BACK_WALL = {
    window: {x: 0.75, width: 1.9, bottom: 1.12, top: 2.36},
    corkboard: [-1.3, 1.72],
    clock: [2.25, 2.05],
} as const;

/** Things on the left wall: z and height of their centre. */
export const LEFT_WALL = {
    crest: [1.05, 1.68],
    shelf: [2.05, 1.5],
} as const;
