import type {Project} from "./projects";

/** What is printed on one page of a project's 3D book. */
export type Page =
    | { kind: "picture" }
    | { kind: "story" }
    | { kind: "facts"; title: string; facts: Project["facts"] };

/**
 * Pages in reading order. The first is printed inside the front cover, and the
 * count must be even. Add entries here to make the books longer.
 */
export function bookPages(project: Project): Page[] {
    const half = Math.ceil(project.facts.length / 2);
    return [
        {kind: "picture"},
        {kind: "story"},
        {kind: "facts", title: "Stack & details", facts: project.facts.slice(0, half)},
        {kind: "facts", title: "", facts: project.facts.slice(half)},
    ];
}

/** How many leaves can be turned after opening the cover. */
export const leafCount = (project: Project) => bookPages(project).length / 2 - 1;
