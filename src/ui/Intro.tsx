import {useEffect, useState} from "react";
import {intro} from "../content/intro";
import {profile} from "../content/profile";
import {useStudio} from "../store/studio";

/** Matches the longest transition below. */
const LEAVE_TIME = 900;

/** The landing page. It shares the 3D view with the studio, which waits beside it as a small model. */
const Intro = () => {
    const ready = useStudio((s) => s.ready);
    const entered = useStudio((s) => s.entered);
    const enter = useStudio((s) => s.enter);
    const [gone, setGone] = useState(false);

    useEffect(() => {
        if (!entered) return;
        const timer = setTimeout(() => setGone(true), LEAVE_TIME);
        return () => clearTimeout(timer);
    }, [entered]);

    if (gone) return null;

    /** Each part is wiped away a little after the one before it. */
    const part = (order: number) => ({
        className: `transition-all duration-500 ease-in ${entered ? "-translate-x-24 opacity-0 portrait:-translate-y-16 portrait:translate-x-0" : ""}`,
        style: {transitionDelay: `${entered ? order * 90 : 0}ms`},
    });

    return (
        <section
            aria-label="Introduction"
            className={`absolute inset-0 flex items-center portrait:items-start ${entered ? "pointer-events-none" : ""}`}
        >
            <div className="intro-text flex w-[46%] flex-col items-start gap-6 pl-[8vw] text-ink portrait:w-full portrait:items-center portrait:gap-4 portrait:px-6 portrait:pt-[7vh] portrait:text-center">
                <div {...part(0)}>
                    <img
                        src={intro.photo}
                        alt={profile.name}
                        width={640}
                        height={695}
                        fetchPriority="high"
                        className="animate-panel h-40 w-40 rounded-full border-[6px] border-cream object-cover shadow-xl portrait:h-32 portrait:w-32"
                    />
                </div>
                <div {...part(1)}>
                    <h1 className="animate-panel text-balance text-5xl font-bold leading-tight portrait:text-3xl">
                        {intro.greeting}
                    </h1>
                </div>
                <div {...part(2)}>
                    <button
                        type="button"
                        disabled={!ready}
                        onClick={enter}
                        className="focus-ring min-h-14 min-w-52 rounded-full bg-honey px-8 font-bold text-ink shadow-lg transition-colors hover:bg-[#eaa64f] disabled:bg-sand disabled:shadow-none"
                    >
                        {ready ? intro.enter : "Setting up…"}
                    </button>
                </div>
            </div>
        </section>
    );
};

export default Intro;
