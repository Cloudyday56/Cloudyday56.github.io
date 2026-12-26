import {create} from "zustand";
import type {StationId} from "../content/menu";
import {TOUR} from "../content/tour";

interface StudioState {
    /** False until the room is ready to be shown. */
    ready: boolean;
    night: boolean;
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
    toggleNight: () => void;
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

const CLOSED = {focus: null, hovered: null, tourStep: null, tourPaused: false};

export const useStudio = create<StudioState>((set) => ({
    ...CLOSED,
    ready: false,
    night: false,
    tourFinished: false,
    moved: false,
    textMode: !canShow3D || new URLSearchParams(window.location.search).get("view") === "text",
    resetCount: 0,
    setReady: (ready) => set({ready}),
    toggleNight: () => set((s) => ({night: !s.night})),
    open: (focus) => set({...CLOSED, focus}),
    close: () => set(CLOSED),
    startTour: () => set({...CLOSED, tourStep: 0, focus: TOUR[0].station}),
    goToStep: (step) =>
        set(step < TOUR.length
            ? {tourStep: Math.max(0, step), focus: TOUR[Math.max(0, step)].station}
            : {...CLOSED, tourFinished: true}),
    setTourPaused: (tourPaused) => set({tourPaused}),
    setHovered: (hovered) => set({hovered}),
    setMoved: () => set({moved: true}),
    setTextMode: (textMode) => set({...CLOSED, textMode}),
    resetView: () => set((s) => ({...CLOSED, moved: false, resetCount: s.resetCount + 1})),
}));
