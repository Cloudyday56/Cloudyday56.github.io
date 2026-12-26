import {courses, education, type Course} from "./education";
import type {StationId} from "./menu";
import {profile} from "./profile";
import {projects} from "./projects";
import {work, type Employer, type Job} from "./work";

export interface TourStep {
    station: StationId;
    title: string;
    /** Set when the step shows one part of an object's content. */
    part?:
        | { kind: "school" }
        | { kind: "course"; course: Course }
        | { kind: "job"; employer: Employer; job: Job };
    /** How long the step stays up, in milliseconds. */
    duration: number;
}

/** Enough time for the camera to arrive and for an unhurried read. */
function readingTime(text: string) {
    const words = text.split(/\s+/).filter(Boolean).length;
    return Math.min(24000, Math.max(6000, 4000 + words * 300));
}

/** Built from the content files, so new jobs, courses and projects join the tour on their own. */
export const TOUR: TourStep[] = [
    {station: "about", title: "About me", duration: readingTime(profile.bio + " " + profile.skills.join(" "))},
    {station: "education", title: "Education", part: {kind: "school"}, duration: readingTime(education.degree)},
    ...courses.map((course): TourStep => ({
        station: "education",
        title: course.name,
        part: {kind: "course", course},
        duration: readingTime([course.description, ...course.highlights].join(" ")),
    })),
    ...work.flatMap((employer) =>
        employer.jobs.map((job): TourStep => ({
            station: "work",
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
    {station: "links", title: "Links", duration: 8000},
];
