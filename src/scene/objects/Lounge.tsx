import {useMemo} from "react";
import {Vector2} from "three";
import {Box} from "../Box";
import {beanbag} from "../geometry";
import {mat} from "../materials";
import {PingPong} from "./PingPong";

export const Beanbag = () => {
    const {geometry, peak} = useMemo(beanbag, []);
    return (
        <>
            <mesh geometry={geometry} material={mat.beanbag} castShadow receiveShadow/>
            <mesh position={[peak.x, peak.y + 0.022, peak.z]} rotation-y={0.5} material={mat.beanbagSeam} castShadow>
                <torusGeometry args={[0.035, 0.012, 10, 20]}/>
            </mesh>
            <group position={[0.2, 0.62, -0.2]} rotation={[-0.45, -0.15, 0.25]}>
                <Box size={[0.34, 0.32, 0.12]} at={[0, 0, 0]} material={mat.cushion} radius={0.055}/>
            </group>
        </>
    );
};

export const SideTable = () => (
    <>
        <mesh position-y={0.42} material={mat.paleWood} castShadow receiveShadow>
            <cylinderGeometry args={[0.3, 0.285, 0.035, 48]}/>
        </mesh>
        {[0, 1, 2].map((i) => (
            <group key={i} rotation-y={(i / 3) * Math.PI * 2}>
                <group position={[0, 0.2, 0.19]} rotation-x={-0.16}>
                    <mesh material={mat.darkWood} castShadow>
                        <cylinderGeometry args={[0.02, 0.013, 0.42, 12]}/>
                    </mesh>
                </group>
            </group>
        ))}
        <group position={[0.02, 0.4375, 0]} rotation-y={0.75}><PingPong/></group>
    </>
);

export const Pouf = () => (
    <>
        <mesh position-y={0.16} scale={[1, 0.6, 1]} material={mat.cushion} castShadow receiveShadow>
            <sphereGeometry args={[0.28, 32, 20]}/>
        </mesh>
        <mesh position-y={0.327} scale={[1, 0.4, 1]} material={mat.blanket}>
            <sphereGeometry args={[0.024, 12, 8]}/>
        </mesh>
        <mesh position-y={0.16} rotation-x={Math.PI / 2} material={mat.blanket}>
            <torusGeometry args={[0.279, 0.008, 8, 48]}/>
        </mesh>
    </>
);

export const BookPile = () => (
    <>
        {([[0.3, 0.045, 0.23, 0, mat.bookBlue], [0.27, 0.035, 0.21, 0.2, mat.cushion], [0.25, 0.04, 0.18, -0.15, mat.bookRed]] as const)
            .map(([w, h, d, turn, material], i) => {
                const y = [0.0225, 0.0625, 0.1][i];
                return (
                    <group key={i} position-y={y} rotation-y={turn}>
                        <Box size={[w, h, d]} at={[0, 0, 0]} material={material} radius={0.006}/>
                        <Box size={[w, h - 0.012, d - 0.01]} at={[0.006, 0, 0]} material={mat.paper} radius={0} cast={false}/>
                    </group>
                );
            })}
    </>
);

export const FloorLamp = () => (
    <>
        <mesh position-y={0.015} material={mat.metal} castShadow receiveShadow>
            <cylinderGeometry args={[0.15, 0.16, 0.03, 36]}/>
        </mesh>
        <mesh position-y={0.75} material={mat.brass} castShadow>
            <cylinderGeometry args={[0.012, 0.012, 1.5, 12]}/>
        </mesh>
        <mesh position-y={1.58} material={mat.lampShade} castShadow>
            <cylinderGeometry args={[0.15, 0.23, 0.3, 36, 1, true]}/>
        </mesh>
        <mesh position-y={1.56} material={mat.bulb}>
            <sphereGeometry args={[0.05, 16, 12]}/>
        </mesh>
    </>
);

const BASKET = [[0, 0], [0.17, 0], [0.2, 0.05], [0.225, 0.2], [0.23, 0.34], [0.215, 0.34], [0.2, 0.2], [0.17, 0.04], [0, 0.03]]
    .map(([x, y]) => new Vector2(x, y));

/** Woven basket with a rolled blanket. */
export const Basket = () => (
    <>
        <mesh material={mat.wicker} castShadow receiveShadow>
            <latheGeometry args={[BASKET, 36]}/>
        </mesh>
        {[0.08, 0.14, 0.2, 0.26, 0.33].map((y) => (
            <mesh key={y} position-y={y} rotation-x={Math.PI / 2} material={mat.wicker} castShadow>
                <torusGeometry args={[0.206 + y * 0.075, 0.012, 8, 40]}/>
            </mesh>
        ))}
        {[[-0.07, 0.33, mat.blanket, 0.2], [0.075, 0.36, mat.cream, -0.15]].map(([x, y, material, tilt]) => (
            <mesh key={x as number} position={[x as number, y as number, 0]} rotation-z={tilt as number}
                  material={material as typeof mat.blanket} castShadow receiveShadow>
                <capsuleGeometry args={[0.068, 0.24, 8, 20]}/>
            </mesh>
        ))}
    </>
);
