import {lazy, Suspense} from "react";
import {SceneBoundary} from "./fallback/SceneBoundary";
import TextVersion from "./fallback/TextVersion";
import {profile} from "./content/profile";
import {useStudio} from "./store/studio";
import InfoPanel from "./ui/InfoPanel";
import Loader from "./ui/Loader";
import Toolbar from "./ui/Toolbar";

const Studio = lazy(async () => {
    // The screen and book covers are painted with this font, so give it a moment to arrive.
    const font = document.fonts.load("700 40px Montserrat").catch(() => {});
    await Promise.race([font, new Promise((done) => setTimeout(done, 1500))]);
    return import("./scene/Studio");
});

export default function App() {
    const night = useStudio((s) => s.night);
    const ready = useStudio((s) => s.ready);
    const textMode = useStudio((s) => s.textMode);
    const setTextMode = useStudio((s) => s.setTextMode);

    if (textMode) return <TextVersion/>;

    return (
        <main className="day-sky fixed inset-0 overflow-hidden">
            <div className={`night-sky absolute inset-0 transition-opacity duration-1000 ${night ? "" : "opacity-0"}`}/>
            <SceneBoundary onError={() => setTextMode(true)}>
                <h1 className="sr-only">{profile.name}'s studio</h1>
                <Suspense fallback={<Loader/>}>
                    <div className={`absolute inset-0 transition-opacity duration-700 ${ready ? "" : "opacity-0"}`}>
                        <Studio/>
                    </div>
                    {ready ? <Toolbar/> : <Loader/>}
                    <InfoPanel/>
                </Suspense>
            </SceneBoundary>
        </main>
    );
}
