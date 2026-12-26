/** Clickable objects and their panel titles. Camera views are in scene/stations.ts. */
export const LABELS = {
    about: "About me",
    work: "Experience",
    education: "Education",
    links: "Links",
    coinxel: "Coinxel",
    easyinvoice: "EasyInvoice",
    stockmounts: "StockMounts",
    "gm-platform": "GM-platform",
};

export type StationId = keyof typeof LABELS;
