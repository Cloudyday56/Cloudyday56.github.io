import {RoundedBox} from "@react-three/drei";
import type {Material} from "three";

interface BoxProps {
    size: [number, number, number];
    at: [number, number, number];
    material: Material;
    /** Edge rounding in metres. 0 gives a plain box. */
    radius?: number;
    cast?: boolean;
}

/** The basic building block: a box with softly rounded edges. */
export const Box = ({size, at, material, radius = 0.015, cast = true}: BoxProps) =>
    radius > 0 ? (
        <RoundedBox args={size} radius={radius} smoothness={2} position={at} material={material}
                    castShadow={cast} receiveShadow/>
    ) : (
        <mesh position={at} material={material} castShadow={cast} receiveShadow>
            <boxGeometry args={size}/>
        </mesh>
    );
