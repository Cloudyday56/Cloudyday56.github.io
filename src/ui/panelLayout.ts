import {SHORT, type StationId} from "../content/menu";

/**
 * Space the info panel takes from the screen, in pixels. Shared by the panel
 * and the camera, so the open object is always centred in what is left.
 */
export function panelSpace(width: number, height: number, station: StationId) {
    return width < height
        ? {right: 0, bottom: Math.round(SHORT.includes(station) ? Math.max(270, height * 0.33) : height * 0.55)}
        : {right: Math.round(Math.min(460, width * 0.46)), bottom: 0};
}
