import {useModel, type ModelName} from "./models";

interface ModelProps {
    name: ModelName;
    part?: string;
    cast?: boolean;
}

/** A model from Blender, or one named part of it. */
export const Model = ({name, part, cast = true}: ModelProps) => (
    <>
        {[...useModel(name)].filter(([id]) => !part || id === part).map(([id, {geometry, material}]) => (
            <mesh key={id} geometry={geometry} material={material} castShadow={cast} receiveShadow/>
        ))}
    </>
);
