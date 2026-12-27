import {useEffect, useRef} from "react";
import {useFrame, useThree} from "@react-three/fiber";
import {CameraControls, CameraControlsImpl} from "@react-three/drei";
import {MathUtils, PerspectiveCamera, Vector3} from "three";
import {STATIONS} from "../scene/stations";
import {useStudio} from "../store/studio";
import {panelSpace} from "../ui/panelLayout";

const {ACTION} = CameraControlsImpl;

const TARGET = new Vector3(0, 0.75, 0);
/** Low enough to look into the garden through the window. */
const HOME_DIRECTION = new Vector3(1, 0.63, 1).normalize();
/** Radius of a sphere that holds the room. Tall screens are limited by the room's wider side. */
const ROOM_RADIUS = {wide: 4.35, tall: 4.7};
const MIN_DISTANCE = 5;
/** How far the room can be turned either way, so only the floor and two walls are ever seen. */
const MAX_TURN = MathUtils.degToRad(33);
const HOME_ANGLE = Math.PI / 4;

/** The intro shows the room small, beside the text (or below it on tall screens). Shifts are shares of the screen. */
const INTRO = {wide: {zoom: 1.5, right: 0.2, down: 0}, tall: {zoom: 1.08, right: 0, down: 0.17}};
const SMOOTH_TIME = 0.35;
/** The move into the studio is slower than normal camera moves. */
const ENTER_TIME = 0.75;
/** Going straight from one object to another takes longer the further apart they are. */
const HOP_TIME = {near: 0.4, perMetre: 0.09, most: 0.8};

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

function moveTo(controls: CameraControls, position: Vector3, target: Vector3, smooth: boolean) {
    const animate = smooth && !reducedMotion.matches;
    void controls.setLookAt(...position.toArray(), ...target.toArray(), animate);
}

const OrbitRig = () => {
    const controls = useRef<CameraControls>(null);
    const camera = useThree((s) => s.camera);
    const width = useThree((s) => s.size.width);
    const height = useThree((s) => s.size.height);
    const focus = useStudio((s) => s.focus);
    const entered = useStudio((s) => s.entered);
    const resetCount = useStudio((s) => s.resetCount);
    const home = useRef(new Vector3());
    /** The view to go back to when an object is closed. */
    const saved = useRef<{ position: Vector3; target: Vector3 } | null>(null);

    // Fit the whole room to the screen, including tall phone screens.
    useEffect(() => {
        const c = controls.current;
        if (!c || !(camera instanceof PerspectiveCamera)) return;

        const aspect = width / height;
        camera.fov = aspect < 1 ? 42 : 30;
        camera.updateProjectionMatrix();

        const halfV = MathUtils.degToRad(camera.fov / 2);
        const halfH = Math.atan(Math.tan(halfV) * aspect);
        const distance = (aspect < 1 ? ROOM_RADIUS.tall : ROOM_RADIUS.wide) / Math.sin(Math.min(halfV, halfH));

        c.maxDistance = distance * 1.2;
        home.current.copy(HOME_DIRECTION).multiplyScalar(distance).add(TARGET);
        if (!useStudio.getState().entered) {
            const {zoom, right, down} = aspect < 1 ? INTRO.tall : INTRO.wide;
            const metresPerPixel = (2 * Math.tan(halfV) * distance * zoom) / height;
            c.enabled = false;
            moveTo(c, HOME_DIRECTION.clone().multiplyScalar(distance * zoom).add(TARGET), TARGET, false);
            void c.setFocalOffset(-right * width * metresPerPixel, -down * height * metresPerPixel, 0, false);
            return;
        }
        if (useStudio.getState().focus) return;
        if (useStudio.getState().moved) {
            // Keep the visitor's angle and only pull the zoom back within range.
            void c.dollyTo(MathUtils.clamp(c.distance, MIN_DISTANCE, c.maxDistance), true);
        } else {
            moveTo(c, home.current, TARGET, false);
        }
    }, [camera, width, height]);

    // The room turns gently behind the intro.
    useFrame(({clock}) => {
        if (entered || reducedMotion.matches) return;
        void controls.current?.rotateAzimuthTo(HOME_ANGLE + Math.sin(clock.elapsedTime * 0.35) * 0.3, false);
    });

    useEffect(() => {
        const c = controls.current;
        if (!c || !entered) return;
        c.smoothTime = ENTER_TIME;
        moveTo(c, home.current, TARGET, true);
        void c.setFocalOffset(0, 0, 0, !reducedMotion.matches);
        c.enabled = true;
        const timer = setTimeout(() => {
            c.smoothTime = SMOOTH_TIME;
        }, ENTER_TIME * 3000);
        return () => clearTimeout(timer);
    }, [entered]);

    // Zoom in on the open object, and return to the exact same view afterwards.
    useEffect(() => {
        const c = controls.current;
        if (!c || !(camera instanceof PerspectiveCamera)) return;

        if (!focus) {
            if (!saved.current) return;
            c.smoothTime = SMOOTH_TIME;
            const {position, target} = useStudio.getState().moved ? saved.current : {position: home.current, target: TARGET};
            moveTo(c, position, target, true);
            void c.setFocalOffset(0, 0, 0, !reducedMotion.matches);
            saved.current = null;
            c.enabled = true;
            return;
        }

        c.enabled = false;
        const hopping = saved.current !== null;
        saved.current ??= {position: c.getPosition(new Vector3(), true), target: c.getTarget(new Vector3(), true)};

        const {target, direction, radius} = STATIONS[focus];
        const panel = panelSpace(width, height);
        const freeShare = Math.min(height - panel.bottom, width - panel.right) / height;
        const halfHeight = Math.tan(MathUtils.degToRad(camera.fov / 2));
        const distance = radius / (halfHeight * freeShare);
        const metresPerPixel = (2 * halfHeight * distance) / height;

        const position = direction.clone().multiplyScalar(distance).add(target);
        c.smoothTime = hopping
            ? Math.min(HOP_TIME.most, HOP_TIME.near + HOP_TIME.perMetre * position.distanceTo(c.getPosition(new Vector3(), false)))
            : SMOOTH_TIME;
        moveTo(c, position, target, true);
        // Shift the view so the object sits in the part of the screen the panel leaves free.
        void c.setFocalOffset(
            (panel.right / 2) * metresPerPixel,
            (panel.bottom / 2) * metresPerPixel,
            0,
            !reducedMotion.matches,
        );
    }, [camera, focus, width, height]);

    useEffect(() => {
        if (resetCount === 0 || !controls.current) return;
        moveTo(controls.current, home.current, TARGET, true);
    }, [resetCount]);

    return (
        <CameraControls
            ref={controls}
            makeDefault
            minDistance={MIN_DISTANCE}
            minAzimuthAngle={HOME_ANGLE - MAX_TURN}
            maxAzimuthAngle={HOME_ANGLE + MAX_TURN}
            minPolarAngle={0.7}
            maxPolarAngle={1.38}
            draggingSmoothTime={0.12}
            dollySpeed={0.6}
            mouseButtons={{
                left: ACTION.ROTATE,
                right: ACTION.ROTATE,
                middle: ACTION.DOLLY,
                wheel: ACTION.DOLLY,
            }}
            touches={{
                one: ACTION.TOUCH_ROTATE,
                two: ACTION.TOUCH_DOLLY_ROTATE,
                three: ACTION.NONE,
            }}
            onControl={useStudio.getState().setMoved}
        />
    );
};

export default OrbitRig;
