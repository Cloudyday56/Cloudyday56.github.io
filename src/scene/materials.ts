import {
    Color,
    DoubleSide,
    MeshBasicMaterial,
    MeshStandardMaterial,
    type MeshStandardMaterialParameters,
} from "three";
import {floorTexture, grainTexture, grassBlockTexture, screenTexture} from "./textures";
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
    cushion: matte("#e3a857", {roughness: 0.95}),
    pot: matte("#d4835b"),
    potPale: matte("#f1e4cf", {roughness: 0.5}),
    soil: matte("#4b3324"),
    crestRed: matte("#c8382f", {roughness: 0.5}),
    paper: matte("#fffaf0"),
    bookRed: matte("#a84a3a"),
    bookBlue: matte("#3f6187"),
    bookGreen: matte("#3f7060"),
    /** White, so each copy in an instanced mesh can carry its own colour. */
    tinted: matte("#ffffff"),
    coin: matte("#f2bb3c", {roughness: 0.35, metalness: 0.35}),
    grassTop: matte("#ffffff", {map: grassBlockTexture("top")}),
    grassSide: matte("#ffffff", {map: grassBlockTexture("side")}),
    grassBottom: matte("#ffffff", {map: grassBlockTexture("bottom")}),
    screen: new MeshBasicMaterial({map: screenTexture(), toneMapped: false}),

    // These glow at night; see Lighting.tsx.
    lampShade: matte("#ffe6bb", {emissive: new Color("#ffb75e"), emissiveIntensity: 0, side: DoubleSide}),
    bulb: matte("#ffedc8", {emissive: new Color("#ffc062"), emissiveIntensity: 0}),
};
