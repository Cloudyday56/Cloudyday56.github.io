import {useModel, type ModelName} from "./models";

/** A model from Blender, or one named part of it. */
export const Model = ({name, part}: { name: ModelName; part?: string }) => (
    <>
        {[...useModel(name)].filter(([id]) => !part || id === part).map(([id, {geometry, material}]) => (
            <mesh key={id} geometry={geometry} material={material} castShadow receiveShadow/>
        ))}
    </>
);
