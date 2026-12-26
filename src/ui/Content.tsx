import {courses, education, type Course} from "../content/education";
import {interests} from "../content/interests";
import {links} from "../content/links";
import {profile} from "../content/profile";
import type {Project} from "../content/projects";
import {work, type Employer, type Job} from "../content/work";

/** Content blocks shared by the info panels and the plain text page. */

const Tags = ({items}: { items: string[] }) => (
    <ul className="mt-3 flex flex-wrap gap-2">
        {items.map((item) => (
            <li key={item} className="rounded-full bg-sand px-3 py-1 text-xs font-bold">{item}</li>
        ))}
    </ul>
);

const LinkButton = ({href, children}: { href: string; children: string }) => (
    <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="focus-ring inline-flex min-h-11 items-center rounded-full bg-ink px-5 text-sm font-bold text-cream transition-colors hover:bg-black"
    >
        {children}
    </a>
);

export const Bio = () => (
    <>
        <p className="font-bold">{profile.title}</p>
        <p className="mt-2">{profile.bio}</p>
        <Tags items={profile.skills}/>
        <p className="mt-4"><span className="font-bold">Interests:</span> {interests.join(", ")}</p>
    </>
);

export const School = () => (
    <div className="flex items-center gap-4">
        <img src={education.crest} alt="" width={72} height={54} className="w-[72px] shrink-0"/>
        <div>
            <p className="font-bold">{education.school}</p>
            <p>{education.degree}</p>
            <p className="text-sm">{education.period}</p>
        </div>
    </div>
);

export const CourseDetails = ({course}: { course: Course }) => (
    <>
        <p className="text-sm">{course.detail}</p>
        <p className="mt-2">{course.description}</p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
            {course.highlights.map((highlight) => <li key={highlight}>{highlight}</li>)}
        </ul>
        <Tags items={course.skills}/>
        {course.links.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-3">
                {course.links.map(({label, url}) => <LinkButton key={url} href={url}>{label}</LinkButton>)}
            </div>
        )}
    </>
);

export const Education = () => (
    <div className="space-y-8">
        <School/>
        {courses.map((course) => (
            <section key={course.name}>
                <h3 className="text-lg font-bold">{course.name}</h3>
                <CourseDetails course={course}/>
            </section>
        ))}
    </div>
);

const EmployerHeader = ({employer: {company, location, logo}}: { employer: Employer }) => (
    <>
        <img src={logo} alt="" width={160} height={86} className="w-40 rounded-lg"/>
        <p className="mt-2 font-bold">{company}</p>
        <p className="text-sm">{location}</p>
    </>
);

const JobBody = ({job}: { job: Job }) => (
    <>
        <p className="text-sm">{job.period}</p>
        <p className="mt-2">{job.description}</p>
        <Tags items={job.skills}/>
    </>
);

/** One job on its own, as shown in the tour. The panel title already names it. */
export const JobDetails = ({employer, job}: { employer: Employer; job: Job }) => (
    <>
        <EmployerHeader employer={employer}/>
        <div className="mt-4"><JobBody job={job}/></div>
    </>
);

export const Work = () => work.map((employer) => (
    <div key={employer.company}>
        <EmployerHeader employer={employer}/>
        {employer.jobs.map((job) => (
            <section key={job.title} className="mt-5">
                <h3 className="font-bold">{job.title}</h3>
                <JobBody job={job}/>
            </section>
        ))}
    </div>
));

export const ProjectDetails = ({project}: { project: Project }) => (
    <div className="space-y-5">
        <img src={project.image} alt={`${project.name} screenshot`} className="aspect-video w-full rounded-xl object-cover object-top"/>
        <p>{project.description}</p>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
            {project.facts.map(({label, value}) => (
                <div key={label}>
                    <dt className="text-sm">{label}</dt>
                    <dd className="font-bold">{value}</dd>
                </div>
            ))}
        </dl>
        <div className="flex flex-wrap gap-3">
            {project.links.map(({label, url}) => <LinkButton key={url} href={url}>{label}</LinkButton>)}
        </div>
    </div>
);

export const Links = () => (
    <div className="flex flex-wrap gap-3">
        {links.map(({label, url}) => <LinkButton key={url} href={url}>{label}</LinkButton>)}
    </div>
);
