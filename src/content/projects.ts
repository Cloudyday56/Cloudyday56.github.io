export interface Project {
    /** Must match an object in menu.ts. */
    id: "stockmounts" | "gm-platform";
    name: string;
    description: string;
    image: string;
    facts: { label: string; value: string }[];
    links: { label: string; url: string }[];
}

export const projects: Project[] = [
    {
        id: "stockmounts",
        name: "StockMounts",
        description:
            "Full-stack web app for stock prediction and trading note management, with ML-powered forecasts and secure authenticated accounts.",
        image: "/images/stockmounts.webp",
        facts: [
            {label: "Frontend", value: "React + TypeScript"},
            {label: "Backend", value: "Python / Flask"},
            {label: "ML", value: "scikit-learn"},
            {label: "Auth", value: "JWT sessions"},
            {label: "DB", value: "PostgreSQL"},
            {label: "Deploy", value: "Render"},
        ],
        links: [
            {label: "Website", url: "https://stockmounts.onrender.com"},
            {label: "Repo", url: "https://github.com/Cloudyday56/StockMounts"},
        ],
    },
    {
        id: "gm-platform",
        name: "GM-platform",
        description:
            "A pixel art 2D platformer made with GameMaker Studio 2 and Aseprite. Collect keys, navigate levels, and master special movement mechanics.",
        image: "/images/gm-platform.webp",
        facts: [
            {label: "Engine", value: "GameMaker"},
            {label: "Art", value: "Aseprite"},
            {label: "Language", value: "GML"},
            {label: "Team", value: "3 contributors"},
            {label: "Genre", value: "Platformer"},
            {label: "Status", value: "Completed"},
        ],
        links: [{label: "Repo", url: "https://github.com/Cloudyday56/GM-platform"}],
    },
];
