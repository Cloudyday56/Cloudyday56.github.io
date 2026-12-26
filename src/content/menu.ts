/** Clickable objects and their panel titles. Camera views are in scene/stations.ts. */
export const LABELS = {
    about: "About & work",
    education: "Education",
    stockmounts: "StockMounts",
    "gm-platform": "GM-platform",
    console: "GM-platform",
    guitar: "Guitar",
    links: "Links",
};

export type StationId = keyof typeof LABELS;

/** Objects with little text get a smaller panel on phones. */
export const SHORT: StationId[] = ["education", "guitar", "links"];
