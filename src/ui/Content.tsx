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
    </>
);

export const Education = () => (
    <div className="flex items-center gap-4">
        <img src={profile.education.crest} alt="" width={72} height={54} className="w-[72px] shrink-0"/>
        <div>
            <p className="font-bold">{profile.education.school}</p>
            <p>{profile.education.degree}</p>
        </div>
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

export const About = () => (
    <div className="space-y-8">
        <section><Bio/></section>
        <section>
            <h3 className="mb-3 text-lg font-bold">Education</h3>
            <Education/>
        </section>
        <section>
            <h3 className="mb-3 text-lg font-bold">Work</h3>
            {work.map((employer) => (
                <div key={employer.company}>
                    <EmployerHeader employer={employer}/>
                    {employer.jobs.map((job) => (
                        <div key={job.title} className="mt-5">
                            <h4 className="font-bold">{job.title}</h4>
                            <JobBody job={job}/>
                        </div>
                    ))}
                </div>
            ))}
        </section>
    </div>
);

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

export const InterestDetails = ({id}: { id: string }) => {
    const text = interests.find((interest) => interest.id === id)?.text;
    return text ? <p>{text}</p> : null;
};
