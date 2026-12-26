export interface Course {
    name: string;
    detail: string;
    description: string;
    highlights: string[];
    skills: string[];
    links: { label: string; url: string }[];
}

export const education = {
    school: "McGill University",
    degree: "Bachelor of Engineering, Software Engineering (Co-op)",
    period: "Sep 2024 – Apr 2028 (expected)",
    crest: "/mcgill-crest.webp",
};

export const courses: Course[] = [
    {
        name: "Applied Machine Learning",
        detail: "COMP 551, team of 3, Oct – Dec 2026",
        description: "Three projects, from a neural network written by hand to fine-tuning a language model.",
        highlights: [
            "Built a neural network from scratch in NumPy that classifies Fashion-MNIST images at 88.8% test accuracy.",
            "Raised that to 92.1% with a CNN in PyTorch, and compared it with a pretrained ResNet18.",
            "Fine-tuned DistilBERT to sort 120K news articles at 95% test accuracy. LoRA reached 94.5% while training only 1% of the parameters.",
        ],
        skills: ["Python", "NumPy", "PyTorch", "scikit-learn", "Hugging Face"],
        links: [],
    },
    {
        name: "Online Fashion Store",
        detail: "ECSE 321, team of 7, Jan – Apr 2026",
        description:
            "A web app for a clothing store, where customers shop, employees prepare orders, and a manager runs the catalog and loyalty program.",
        highlights: [
            "Frontend lead.",
            "Built and tested the account service and its REST API.",
            "Built sign-up and login, the profile page, and address selection at checkout.",
        ],
        skills: ["Java", "Spring Boot", "PostgreSQL", "Vue.js"],
        links: [{label: "Repo", url: "https://github.com/McGill-ECSE321-W26/ecse321-project-06"}],
    },
];
