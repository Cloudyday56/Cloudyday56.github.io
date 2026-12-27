import {courses, education} from "./education";
import type {StationId} from "./menu";
import {profile} from "./profile";
import {projects} from "./projects";
import {work} from "./work";

/** Each step opens one object, with the same panel as a click on it. */
export interface TourStep {
    station: StationId;
    /** How long the step stays up, in milliseconds. */
    duration: number;
}

/** Enough time for the camera to arrive and for an unhurried read. */
function readingTime(...texts: string[]) {
    const words = texts.join(" ").split(/\s+/).filter(Boolean).length;
    return Math.min(40000, Math.max(6000, 4000 + words * 300));
}

/**
 * Built from the content files, so new projects join the tour on their own.
 * Education and work have a lot of text, so they get half the time: enough to skim.
 */
export const TOUR: TourStep[] = [
    {station: "about", duration: readingTime(profile.bio, ...profile.skills)},
    {
        station: "education",
        duration: readingTime(education.degree, ...courses.flatMap((course) => [course.description, ...course.highlights])) / 2,
    },
    {station: "work", duration: readingTime(...work.flatMap(({jobs}) => jobs.map((job) => job.description))) / 2},
    ...projects.map((project): TourStep => ({
        station: project.id,
        duration: readingTime(project.description, ...project.facts.flatMap((fact) => [fact.label, fact.value])),
    })),
    {station: "links", duration: 8000},
];

/** The object before (-1) or after (1) this one, in the order of the tour. The ends join up. */
export function neighbour(station: StationId, by: 1 | -1) {
    const at = TOUR.findIndex((step) => step.station === station);
    return TOUR[(at + by + TOUR.length) % TOUR.length].station;
}
