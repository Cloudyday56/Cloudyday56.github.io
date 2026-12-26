import {
    Color,
    DoubleSide,
    MeshBasicMaterial,
    MeshStandardMaterial,
    type MeshStandardMaterialParameters,
} from "three";
import {clockTexture, floorTexture, grainTexture, grassBlockTexture, rugTexture, screenTexture} from "./textures";
import {ROOM} from "./layout";

const matte = (color: string, extra: MeshStandardMaterialParameters = {}) =>
    new MeshStandardMaterial({color, roughness: 0.85, ...extra});

const floorMap = floorTexture();
floorMap.repeat.set(ROOM.size / 2.2, ROOM.size / 1.5);
const grain = grainTexture();

/** Shared materials: one of each keeps the look consistent and drawing cheap. */
export const mat = {
    floor: matte("#dcc2a2", {map: floorMap, roughness: 0.42}),
    wall: matte("#f1e0c6"),
    board: matte("#dcb88a", {roughness: 0.7}),
    trim: matte("#fdf6ea"),
    base: matte("#8a5a36", {map: grain}),
    wood: matte("#b57f4f", {map: grain, roughness: 0.6}),
    darkWood: matte("#8a5a3a", {map: grain, roughness: 0.6}),
    paleWood: matte("#d9b283", {map: grain, roughness: 0.65}),
    rug: matte("#ffffff", {map: rugTexture(), roughness: 1}),
    beanbag: matte("#6f957f", {roughness: 0.95}),
    beanbagSeam: matte("#557764", {roughness: 0.95}),
    cushion: matte("#e3a857", {roughness: 0.95}),
    curtain: matte("#efc98f", {roughness: 1, side: DoubleSide}),
    blanket: matte("#d9795a", {roughness: 1}),
    wicker: matte("#cfa06a", {roughness: 0.95}),
    leaf: matte("#5f9a54", {side: DoubleSide, roughness: 0.65}),
    leafDark: matte("#3f7a4a", {side: DoubleSide, roughness: 0.65}),
    pot: matte("#d4835b"),
    potPale: matte("#f1e4cf", {roughness: 0.5}),
    soil: matte("#4b3324"),
    metal: matte("#4a4541", {roughness: 0.35, metalness: 0.4}),
    brass: matte("#d8a955", {roughness: 0.3, metalness: 0.6}),
    charcoal: matte("#35333a", {roughness: 0.55}),
    cream: matte("#fbeedb", {roughness: 0.6}),
    mug: matte("#d9694f", {roughness: 0.3}),
    coffee: matte("#4a2c1a", {roughness: 0.2}),
    cork: matte("#d6aa76"),
    paper: matte("#fffaf0"),
    crumpled: matte("#fffaf0", {flatShading: true}),
    bookRed: matte("#a84a3a"),
    bookBlue: matte("#3f6187"),
    /** White, so each copy in an instanced mesh can carry its own colour. */
    tinted: matte("#ffffff"),
    guitarTop: matte("#e8b067", {map: grain, roughness: 0.3}),
    guitarSide: matte("#7d3f26", {roughness: 0.28}),
    ebony: matte("#3a2720", {roughness: 0.45}),
    nylon: matte("#fff8ea", {roughness: 0.3}),
    rubber: matte("#c93f38", {roughness: 0.75}),
    clock: matte("#ffffff", {map: clockTexture()}),
    grassTop: matte("#ffffff", {map: grassBlockTexture("top")}),
    grassSide: matte("#ffffff", {map: grassBlockTexture("side")}),
    grassBottom: matte("#ffffff", {map: grassBlockTexture("bottom")}),
    screen: new MeshBasicMaterial({map: screenTexture(), toneMapped: false}),

    // These glow at night; see Lighting.tsx.
    lampShade: matte("#ffe6bb", {emissive: new Color("#ffb75e"), emissiveIntensity: 0, side: DoubleSide}),
    bulb: matte("#ffedc8", {emissive: new Color("#ffc062"), emissiveIntensity: 0}),
};
