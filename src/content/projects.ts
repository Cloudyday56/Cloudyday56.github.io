/** Projects shown as books on the shelf. Coinxel is the voxel island on the cabinet. */
export type BookId = "easyinvoice" | "stockmounts" | "gm-platform";

export interface Project {
    /** Must match an object in menu.ts. */
    id: BookId | "coinxel";
    name: string;
    description: string;
    image: string;
    facts: { label: string; value: string }[];
    links: { label: string; url: string }[];
}

export type BookProject = Project & { id: BookId };
export const isBook = (project: Project): project is BookProject => project.id !== "coinxel";

export const projects: Project[] = [
    {
        id: "coinxel",
        name: "Coinxel",
        description:
            "A 3D voxel world for learning how stock trading works. Buy, sell short and trade options, then reshape the price curve and watch every position recalculate.",
        image: "/coinxel.webp",
        facts: [
            {label: "Simulation", value: "C++ and raylib"},
            {label: "Interface", value: "TypeScript"},
            {label: "Runs on", value: "WebAssembly"},
            {label: "Options", value: "Black-Scholes pricing"},
            {label: "Shorting", value: "Margin calls"},
            {label: "Deploy", value: "GitHub Actions"},
        ],
        links: [
            {label: "Play it", url: "https://cloudyday56.github.io/Coinxel/"},
            {label: "Repo", url: "https://github.com/Cloudyday56/Coinxel"},
        ],
    },
    {
        id: "easyinvoice",
        name: "EasyInvoice",
        description:
            "Takes supplier invoices from upload to payment, with fraud scoring, approval routing and a tamper-evident audit trail. Built at the CodeJam 16 hackathon.",
        image: "/easyinvoice.webp",
        facts: [
            {label: "Frontend", value: "React + TypeScript"},
            {label: "Backend", value: "Java, Spring Boot"},
            {label: "DB", value: "PostgreSQL"},
            {label: "Deploy", value: "Docker Compose"},
            {label: "Event", value: "CodeJam 16"},
            {label: "My part", value: "Backend, team of 2"},
        ],
        links: [{label: "Repo", url: "https://github.com/Cloudyday56/EasyInvoice"}],
    },
    {
        id: "stockmounts",
        name: "StockMounts",
        description:
            "Full-stack web app for stock prediction and trading note management, with ML-powered forecasts and secure authenticated accounts.",
        image: "/stockmounts.webp",
        facts: [
            {label: "Frontend", value: "React"},
            {label: "Backend", value: "Node.js + Express"},
            {label: "ML", value: "FastAPI, scikit-learn"},
            {label: "Auth", value: "JWT, GitHub OAuth"},
            {label: "DB", value: "MongoDB"},
            {label: "Deploy", value: "Docker, Render"},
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
        image: "/gm-platform.webp",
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
