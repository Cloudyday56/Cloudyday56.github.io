import {create} from "zustand";
import type {StationId} from "../content/menu";
import {TOUR} from "../content/tour";

interface StudioState {
    /** False until the room is ready to be shown. */
    ready: boolean;
    /** False while the intro page is up. */
    entered: boolean;
    night: boolean;
    music: boolean;
    /** Which garden is outside the window; see scene/garden.ts. */
    view: number;
    /** How many leaves are turned in the open book. */
    bookLeaf: number;
    /** True while the mouse is over a small surprise, such as the mug. */
    overEgg: boolean;
    /** The object the camera is zoomed in on. */
    focus: StationId | null;
    /** The object under the mouse. */
    hovered: StationId | null;
    /** The current tour step, or null outside the tour. */
    tourStep: number | null;
    tourPaused: boolean;
    tourFinished: boolean;
    /** True once the visitor has turned or zoomed the room. */
    moved: boolean;
    /** Shows the plain page instead of the 3D room. */
    textMode: boolean;
    /** Incremented to ask the camera to return to the panorama. */
    resetCount: number;
    setReady: (ready: boolean) => void;
    enter: () => void;
    toggleNight: () => void;
    toggleMusic: () => void;
    nextView: () => void;
    setBookLeaf: (leaf: number) => void;
    setOverEgg: (over: boolean) => void;
    open: (station: StationId) => void;
    close: () => void;
    startTour: () => void;
    /** Moves the tour; stepping past the end finishes it. */
    goToStep: (step: number) => void;
    setTourPaused: (paused: boolean) => void;
    setHovered: (station: StationId | null) => void;
    setMoved: () => void;
    setTextMode: (textMode: boolean) => void;
    resetView: () => void;
}

function supportsWebGL() {
    try {
        return !!document.createElement("canvas").getContext("webgl2");
    } catch {
        return false;
    }
}

export const canShow3D = supportsWebGL();

const CLOSED = {focus: null, hovered: null, tourStep: null, tourPaused: false, bookLeaf: 0, overEgg: false};

export const useStudio = create<StudioState>((set) => ({
    ...CLOSED,
    ready: false,
    entered: false,
    night: false,
    music: false,
    view: 0,
    tourFinished: false,
    moved: false,
    textMode: !canShow3D || new URLSearchParams(window.location.search).get("view") === "text",
    resetCount: 0,
    setReady: (ready) => set({ready}),
    enter: () => set({entered: true}),
    toggleNight: () => set((s) => ({night: !s.night})),
    toggleMusic: () => set((s) => ({music: !s.music})),
    nextView: () => set((s) => ({view: s.view + 1})),
    setBookLeaf: (bookLeaf) => set({bookLeaf}),
    setOverEgg: (overEgg) => set({overEgg}),
    open: (focus) => set({...CLOSED, focus}),
    close: () => set(CLOSED),
    startTour: () => set({...CLOSED, tourStep: 0, focus: TOUR[0].station}),
    goToStep: (step) =>
        set(step < TOUR.length
            ? {tourStep: Math.max(0, step), bookLeaf: 0, focus: TOUR[Math.max(0, step)].station}
            : {...CLOSED, tourFinished: true}),
    setTourPaused: (tourPaused) => set({tourPaused}),
    setHovered: (hovered) => set({hovered}),
    setMoved: () => set({moved: true}),
    setTextMode: (textMode) => set({...CLOSED, textMode}),
    resetView: () => set((s) => ({...CLOSED, moved: false, resetCount: s.resetCount + 1})),
}));
