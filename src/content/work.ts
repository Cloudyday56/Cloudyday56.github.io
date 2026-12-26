export interface Job {
    title: string;
    period: string;
    description: string;
    skills: string[];
}

export interface Employer {
    company: string;
    location: string;
    logo: string;
    jobs: Job[];
}

export const work: Employer[] = [
    {
        company: "TS Imagine",
        location: "Montreal, QC",
        logo: "/images/ts-imagine.webp",
        jobs: [
            {
                title: "DevOps Intern",
                period: "May 2026 – Aug 2026",
                description:
                    "Developed an internal release management tool using Spring Boot and Angular to automate workflows. Optimized backend latency through parallel API calls, improved Docker configurations, and containerized deployment baselines using Kubernetes.",
                skills: ["Java Spring Boot", "Angular", "Docker", "Kubernetes", "API Integration"],
            },
            {
                title: "Java Developer Intern",
                period: "Sep 2025 – Dec 2025",
                description:
                    "Maintained backend Java services and designed responsive web features using React and TypeScript. Wrote extensive Cucumber integration tests for regressions and ensured reliable product releases.",
                skills: ["Java", "React", "TypeScript", "Cucumber", "Integration Testing"],
            },
        ],
    },
];
