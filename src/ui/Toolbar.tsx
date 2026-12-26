import {unlockAudio} from "../audio/music";
import {useStudio} from "../store/studio";
import Icon from "./Icon";

/** The only controls shown over the room. They step aside while something is open. */
const Toolbar = () => {
    const night = useStudio((s) => s.night);
    const music = useStudio((s) => s.music);
    const moved = useStudio((s) => s.moved);
    const finished = useStudio((s) => s.tourFinished);
    const focused = useStudio((s) => s.focus !== null);
    const {toggleNight, toggleMusic, resetView, startTour} = useStudio.getState();
    if (focused) return null;

    return (
        <div className="absolute inset-x-0 bottom-[max(1.25rem,env(safe-area-inset-bottom))] flex animate-panel justify-center">
            <div className="relative flex items-center gap-3">
                <button type="button" className="round-button bg-cream" onClick={toggleNight}
                        aria-label={night ? "Switch to day" : "Switch to night"}>
                    <Icon name={night ? "sun" : "moon"}/>
                </button>
                <button type="button" onClick={startTour}
                        className="focus-ring flex min-h-14 items-center gap-2 whitespace-nowrap rounded-full bg-honey pl-5 pr-7 font-bold text-ink shadow-lg transition-colors hover:bg-[#eaa64f]">
                    <Icon name="play"/>
                    {finished ? "Replay tour" : "Play tour"}
                </button>
                <button type="button" className={`round-button ${music ? "bg-honey" : "bg-cream"}`} onClick={() => {
                            if (!music) unlockAudio();
                            toggleMusic();
                        }}
                        aria-label="Music" aria-pressed={music}>
                    <Icon name="music"/>
                </button>
                {/* Only there when there is something to reset, and never shifts the others. */}
                {moved && (
                    <button type="button" className="round-button absolute left-full ml-3 bg-cream" onClick={resetView}
                            aria-label="Reset view">
                        <Icon name="reset"/>
                    </button>
                )}
            </div>
        </div>
    );
};

export default Toolbar;
