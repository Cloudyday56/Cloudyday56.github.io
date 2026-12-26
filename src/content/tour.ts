import {interests} from "./interests";
import type {StationId} from "./menu";
import {profile} from "./profile";
import {projects} from "./projects";
import {work, type Employer, type Job} from "./work";

export interface TourStep {
    station: StationId;
    title: string;
    /** Set when the step shows one part of the computer's content. */
    part?: { kind: "bio" } | { kind: "job"; employer: Employer; job: Job };
    /** How long the step stays up, in milliseconds. */
    duration: number;
}

/** Enough time for the camera to arrive and for an unhurried read. */
function readingTime(text: string) {
    const words = text.split(/\s+/).filter(Boolean).length;
    return Math.min(24000, Math.max(6000, 4000 + words * 300));
}

/** Built from the content files, so new jobs and projects join the tour on their own. */
export const TOUR: TourStep[] = [
    {station: "about", title: "About", part: {kind: "bio"}, duration: readingTime(profile.bio)},
    {station: "education", title: "Education", duration: readingTime(profile.education.degree)},
    ...work.flatMap((employer) =>
        employer.jobs.map((job): TourStep => ({
            station: "about",
            title: job.title,
            part: {kind: "job", employer, job},
            duration: readingTime(job.description),
        })),
    ),
    ...projects.map((project): TourStep => ({
        station: project.id,
        title: project.name,
        duration: readingTime(project.description + " " + project.facts.map((f) => f.label + " " + f.value).join(" ")),
    })),
    ...interests.map(({id, name, text}): TourStep => ({station: id, title: name, duration: readingTime(text)})),
    {station: "links", title: "Links", duration: 8000},
];
