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
    bookshelf: {position: [-1.98, 0, -HALF + 0.2], rotation: 0, footprint: [1.5, 0.36]},
    // Drawn a little over life size so it reads from the panorama.
    guitar: {position: [-0.88, 0, -HALF + 0.5], rotation: 0.25, footprint: [0.62, 0.68]},
    tallPlant: {position: [2.36, 0, -2.3], rotation: 0, footprint: [0.6, 0.6]},

    // Left wall
    desk: {position: [-HALF + 0.42, 0, -1], rotation: FACING_RIGHT, footprint: [0.75, 1.8]},
    chair: {position: [-1.55, 0, -0.8], rotation: -FACING_RIGHT + 0.4, footprint: [0.6, 0.6]},
    pcTable: {position: [-HALF + 0.34, 0, 0.26], rotation: FACING_RIGHT, footprint: [0.56, 0.6]},
    bin: {position: [-HALF + 0.26, 0, 0.8], rotation: 0, footprint: [0.3, 0.3]},
    cabinet: {position: [-HALF + 0.25, 0, 1.55], rotation: FACING_RIGHT, footprint: [0.42, 1]},
    cornerPlant: {position: [-HALF + 0.4, 0, 2.42], rotation: 1.2, footprint: [0.6, 0.6]},

    // Lounge
    beanbag: {position: [1.6, 0, 0.1], rotation: -0.5, footprint: [1.15, 1.15]},
    floorLamp: {position: [2.42, 0, -0.95], rotation: 0, footprint: [0.46, 0.46]},
    sideTable: {position: [0.5, 0, 0.75], rotation: 0.4, footprint: [0.6, 0.6]},
    pouf: {position: [1.25, 0, 1.45], rotation: 0.2, footprint: [0.55, 0.55]},
    basket: {position: [2.4, 0, 0.95], rotation: 0.3, footprint: [0.5, 0.5]},
    bookPile: {position: [2.2, 0, 1.6], rotation: 0.35, footprint: [0.35, 0.3]},
} satisfies Record<string, Placement>;

export const RUG = {position: [1.2, 0, 0.55] as const, radius: 1.25};

/** The floor-to-ceiling window in the back wall. */
export const WINDOW = {x: 0.72, width: 2.9, bottom: 0.1, top: 2.34};

/** Things on the left wall: z and height of their centre. */
export const LEFT_WALL = {
    corkboard: [-1, 1.86],
    shelf: [0.26, 1.62],
    crest: [1.55, 1.68],
    clock: [2.4, 1.85],
} as const;
