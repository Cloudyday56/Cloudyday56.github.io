import {TOUR} from "../content/tour";
import {useStudio} from "../store/studio";
import Icon from "./Icon";

const TourControls = ({step}: { step: number }) => {
    const paused = useStudio((s) => s.tourPaused);
    const {goToStep, setTourPaused} = useStudio.getState();
    const button = "round-button bg-sand hover:bg-honey disabled:opacity-40 disabled:hover:bg-sand";

    return (
        <div className="shrink-0">
            <div className="h-1 bg-sand">
                {/* The bar is also the timer: the tour moves on when it fills. */}
                <div
                    key={step}
                    className="h-full origin-left animate-fill bg-honey"
                    style={{animationDuration: `${TOUR[step].duration}ms`, animationPlayState: paused ? "paused" : "running"}}
                    onAnimationEnd={() => goToStep(step + 1)}
                />
            </div>
            <div className="flex items-center gap-2 px-6 py-3">
                <button type="button" className={button} disabled={step === 0} aria-label="Previous"
                        onClick={() => goToStep(step - 1)}>
                    <Icon name="back"/>
                </button>
                <button type="button" className={button} aria-label={paused ? "Resume tour" : "Pause tour"}
                        onClick={() => setTourPaused(!paused)}>
                    <Icon name={paused ? "play" : "pause"}/>
                </button>
                <button type="button" className={button} aria-label={step === TOUR.length - 1 ? "Finish tour" : "Next"}
                        onClick={() => goToStep(step + 1)}>
                    <Icon name="next"/>
                </button>
                <p className="ml-auto text-sm">{step + 1} of {TOUR.length}</p>
            </div>
        </div>
    );
};

export default TourControls;
