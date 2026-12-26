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
        logo: "/ts-imagine.webp",
        jobs: [
            {
                title: "DevOps Intern",
                period: "May 2026 – Aug 2026",
                description:
                    "Built an internal release management platform that connects Bitbucket, Jira and Microsoft Teams to automate release workflows. Cut API response latency by 50% with parallel calls and caching, deployed a new service to Kubernetes, and built the baseline prompt testing suite for the company's MCP server, with an LLM as the judge.",
                skills: ["Java", "Spring Boot", "Angular", "Docker", "Kubernetes", "Vertex AI"],
            },
            {
                title: "Java Developer Intern",
                period: "Sep 2025 – Dec 2025",
                description:
                    "Developed a web application end to end with Java and React, from backend services to the interface and integration tests. Wrote Cucumber regression tests that run in the TeamCity delivery pipeline, then demoed and delivered the app to account managers.",
                skills: ["Java", "React", "Docker", "Cucumber", "TeamCity"],
            },
        ],
    },
];
