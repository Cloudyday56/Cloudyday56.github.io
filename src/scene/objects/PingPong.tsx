import {Model} from "../Model";
import {Ball} from "./Ball";

/** A table tennis bat lying flat, with a ball on it that bounces when clicked. The origin is the table top. */
export const PingPong = () => (
    <>
        <Model name="extras" part="bat"/>
        <Ball position={[0, 0.071, -0.077]}/>
    </>
);
