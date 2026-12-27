import {useEffect, useRef, useState} from "react";
import {LABELS, type StationId} from "../content/menu";
import {leafCount} from "../content/pages";
import {isBook, projects, type Project} from "../content/projects";
import {neighbour} from "../content/tour";
import {useStudio} from "../store/studio";
import {Bio, Education, Links, ProjectDetails, Work} from "./Content";
import Icon from "./Icon";
import TourControls from "./TourControls";
import {panelSpace} from "./panelLayout";

/** Turns the pages of the open 3D book, for keyboards and small screens. */
const PageTurner = ({project}: { project: Project }) => {
    const leaf = useStudio((s) => s.bookLeaf);
    const last = leaf >= leafCount(project);
    return (
        <button
            type="button"
            onClick={() => useStudio.getState().setBookLeaf(last ? 0 : leaf + 1)}
            className="pill mb-4 flex items-center gap-2 bg-sand hover:bg-honey"
        >
            <Icon name="page"/>
            {last ? "Back to the first page" : "Turn the page"}
        </button>
    );
};

/** Goes straight to the object before or after this one, without returning to the room. */
const Browse = ({from, by}: { from: StationId; by: 1 | -1 }) => {
    const to = neighbour(from, by);
    const name = `${by > 0 ? "Next" : "Previous"}: ${LABELS[to]}`;
    return (
        <button type="button" onClick={() => useStudio.getState().open(to)} aria-label={name}
                className="round-button bg-sand hover:bg-honey">
            <Icon name={by > 0 ? "next" : "back"}/>
        </button>
    );
};

const PanelContent = ({station}: { station: StationId }) => {
    switch (station) {
        case "about":
            return <Bio/>;
        case "links":
            return <Links/>;
        case "work":
            return <Work/>;
        case "education":
            return <Education/>;
        default: {
            const project = projects.find((p) => p.id === station);
            if (!project) return null;
            return (
                <>
                    {isBook(project) && <PageTurner project={project}/>}
                    <ProjectDetails project={project}/>
                </>
            );
        }
    }
};

function useWindowSize() {
    const [size, setSize] = useState({width: window.innerWidth, height: window.innerHeight});
    useEffect(() => {
        const update = () => setSize({width: window.innerWidth, height: window.innerHeight});
        window.addEventListener("resize", update);
        return () => window.removeEventListener("resize", update);
    }, []);
    return size;
}

const InfoPanel = () => {
    const focus = useStudio((s) => s.focus);
    const tourStep = useStudio((s) => s.tourStep);
    const {open, close, goToStep, setTourPaused} = useStudio.getState();
    const {width, height} = useWindowSize();
    const closeButton = useRef<HTMLButtonElement>(null);
    const isOpen = focus !== null;

    useEffect(() => {
        if (!isOpen) return;
        const opener = document.activeElement;
        const onKeyDown = (e: KeyboardEvent) => {
            const {focus: current, tourStep: step} = useStudio.getState();
            if (e.key === "Escape") close();
            const by = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
            if (!by || !current) return;
            if (step !== null) goToStep(step + by);
            else open(neighbour(current, by));
        };
        window.addEventListener("keydown", onKeyDown);
        return () => {
            window.removeEventListener("keydown", onKeyDown);
            if (opener instanceof HTMLElement && opener.isConnected) opener.focus({preventScroll: true});
        };
    }, [isOpen, open, close, goToStep]);

    useEffect(() => {
        if (isOpen) closeButton.current?.focus({preventScroll: true});
    }, [isOpen]);

    if (!focus) return null;
    // Visitors who start reading or scrolling keep the page until they press play again.
    const holdTour = tourStep !== null ? () => setTourPaused(true) : undefined;

    const {right, bottom} = panelSpace(width, height);
    const place = bottom
        ? {left: 0, right: 0, bottom: 0, height: bottom}
        : {right: 0, top: 0, maxHeight: "100%", width: right};

    return (
        <aside
            role="dialog"
            aria-labelledby="panel-title"
            style={place}
            className="absolute flex animate-panel flex-col p-3 text-ink"
        >
            <div className="flex min-h-0 flex-col overflow-hidden portrait:flex-1 rounded-2xl bg-cream shadow-xl">
                <div className="flex items-center justify-between gap-4 px-6 pb-2 pt-4">
                    <h2 id="panel-title" className="text-2xl font-bold">{LABELS[focus]}</h2>
                    <div className="flex shrink-0 gap-2">
                        {/* The tour has its own controls below. */}
                        {tourStep === null && <><Browse from={focus} by={-1}/><Browse from={focus} by={1}/></>}
                        <button
                            ref={closeButton}
                            type="button"
                            onClick={close}
                            aria-label="Close"
                            className="round-button bg-sand hover:bg-honey"
                        >
                            <Icon name="close"/>
                        </button>
                    </div>
                </div>
                <div
                    key={tourStep ?? focus}
                    onWheel={holdTour}
                    onPointerDown={holdTour}
                    className="min-h-0 flex-1 animate-panel overflow-y-auto overscroll-contain px-6 pb-6 pt-2 leading-relaxed"
                >
                    <PanelContent station={focus}/>
                </div>
                {tourStep !== null && <TourControls step={tourStep}/>}
            </div>
        </aside>
    );
};

export default InfoPanel;
