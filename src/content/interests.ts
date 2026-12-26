export interface Interest {
    id: "guitar";
    name: string;
    /** Leave empty to show only the name. */
    text: string;
}

export const interests: Interest[] = [{id: "guitar", name: "Guitar", text: "I play guitar."}];
