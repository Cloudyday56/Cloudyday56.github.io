import {interests} from "../content/interests";
import {profile} from "../content/profile";
import {projects} from "../content/projects";
import {canShow3D, useStudio} from "../store/studio";
import {About, Links, ProjectDetails} from "../ui/Content";

/** Everything in the studio as a normal page, for devices without 3D and for screen readers. */
const TextVersion = () => {
    const setTextMode = useStudio((s) => s.setTextMode);

    return (
        <main className="fixed inset-0 overflow-y-auto bg-cream text-ink">
            <div className="mx-auto max-w-2xl space-y-12 px-6 py-10 leading-relaxed">
                <header className="flex flex-wrap items-center justify-between gap-4">
                    <h1 className="text-3xl font-bold">{profile.name}'s studio</h1>
                    {canShow3D ? (
                        <button type="button" className="pill bg-sand hover:bg-honey" onClick={() => setTextMode(false)}>
                            Open the 3D studio
                        </button>
                    ) : (
                        <p>Your browser can't show the 3D studio, so here is everything in it.</p>
                    )}
                </header>

                <section>
                    <h2 className="mb-3 text-2xl font-bold">About & work</h2>
                    <About/>
                </section>

                {projects.map((project) => (
                    <section key={project.id}>
                        <h2 className="mb-3 text-2xl font-bold">{project.name}</h2>
                        <ProjectDetails project={project}/>
                    </section>
                ))}

                <section>
                    <h2 className="mb-3 text-2xl font-bold">Interests</h2>
                    <ul className="space-y-2">
                        {interests.map(({id, name, text}) => (
                            <li key={id}><span className="font-bold">{name}</span>{text && `: ${text}`}</li>
                        ))}
                    </ul>
                </section>

                <section>
                    <h2 className="mb-3 text-2xl font-bold">Links</h2>
                    <Links/>
                </section>
            </div>
        </main>
    );
};

export default TextVersion;
