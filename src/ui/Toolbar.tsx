import {useStudio} from "../store/studio";
import Icon from "./Icon";

/** The only controls shown over the room. They step aside while something is open. */
const Toolbar = () => {
    const night = useStudio((s) => s.night);
    const moved = useStudio((s) => s.moved);
    const finished = useStudio((s) => s.tourFinished);
    const focused = useStudio((s) => s.focus !== null);
    const {toggleNight, resetView, startTour} = useStudio.getState();
    if (focused) return null;

    return (
        <div className="absolute inset-x-0 bottom-[max(1.25rem,env(safe-area-inset-bottom))] flex items-center justify-center gap-3">
            <button type="button" className="round-button bg-cream" onClick={toggleNight}
                    aria-label={night ? "Switch to day" : "Switch to night"}>
                <Icon name={night ? "sun" : "moon"}/>
            </button>
            <button type="button" onClick={startTour}
                    className="focus-ring flex min-h-14 items-center gap-2 rounded-full bg-honey pl-5 pr-7 font-bold text-ink shadow-lg transition-colors hover:bg-[#eaa64f]">
                <Icon name="play"/>
                {finished ? "Replay tour" : "Play tour"}
            </button>
            {/* Keeps the play button centred while there is nothing to reset. */}
            <button type="button" className={`round-button bg-cream ${moved ? "" : "invisible"}`} onClick={resetView}
                    aria-label="Reset view">
                <Icon name="reset"/>
            </button>
        </div>
    );
};

export default Toolbar;
