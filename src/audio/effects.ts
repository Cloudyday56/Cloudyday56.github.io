import {audioFor} from "./music";

/**
 * Small sounds for the things in the room that react to a click. All are made
 * from tones and noise as they play, so there are no audio files.
 *
 * ADJUST HERE: 1 is the normal loudness, 0.5 is half, 2 is double and 0 is off.
 * "all" changes everything at once.
 */
const LOUDNESS = {
    all: 1,
    ball: 1,
    grass: 2,
    coffee: 1,
    chair: 2,
    pc: 1,
    window: 0.5,
    leaves: 1,
};
type Sound = Exclude<keyof typeof LOUDNESS, "all">;

/** Where a sound goes, and when it starts. */
interface Out {
    ctx: BaseAudioContext;
    to: AudioNode;
    time: number;
}

const vary = (amount: number) => 1 + (Math.random() * 2 - 1) * amount;

// ---------- building blocks ----------

let hiss: AudioBuffer | undefined;

/** Two seconds of noise, long enough that a loop of it is not heard as one. */
function noiseBuffer(ctx: BaseAudioContext) {
    if (hiss?.sampleRate === ctx.sampleRate) return hiss;
    hiss = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const data = hiss.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    return hiss;
}

/** A tone that starts at once and dies away. fade is roughly how long it rings, in seconds. */
function knock({ctx, to, time}: Out, from: number, down: number, volume: number, fade: number) {
    const tone = ctx.createOscillator();
    tone.frequency.setValueAtTime(from, time);
    tone.frequency.exponentialRampToValueAtTime(down, time + fade);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(volume, time + 0.001);
    gain.gain.setTargetAtTime(0, time + 0.001, fade / 3);
    tone.connect(gain).connect(to);
    tone.start(time);
    tone.stop(time + fade * 3);
}

/** Looping noise through a filter, silent until its gain is raised. */
function air({ctx, to, time}: Out, type: BiquadFilterType, pitch: number, narrow: number) {
    const source = ctx.createBufferSource();
    source.buffer = noiseBuffer(ctx);
    source.loop = true;
    const filter = ctx.createBiquadFilter();
    filter.type = type;
    filter.frequency.value = pitch;
    filter.Q.value = narrow;
    const gain = ctx.createGain();
    gain.gain.value = 0;
    source.connect(filter).connect(gain).connect(to);
    source.start(time, Math.random() * 1.5);
    return {source, filter, gain: gain.gain};
}

/** A very short burst of noise. */
function tick(out: Out, pitch: number, narrow: number, volume: number, fade: number) {
    const {source, gain} = air(out, "bandpass", pitch, narrow);
    gain.setValueAtTime(0, out.time);
    gain.linearRampToValueAtTime(volume, out.time + 0.001);
    gain.setTargetAtTime(0, out.time + 0.001, fade / 3);
    source.stop(out.time + fade * 3);
}

const later = (out: Out, seconds: number): Out => ({...out, time: out.time + seconds});

/** Points of [seconds from the start, value], joined up. */
type Curve = [number, number][];

/** A tone whose pitch and loudness follow a curve. */
function glide({ctx, to, time}: Out, type: OscillatorType, pitch: Curve, loud: Curve) {
    const tone = ctx.createOscillator();
    tone.type = type;
    tone.frequency.setValueAtTime(pitch[0][1], time);
    for (const [at, value] of pitch.slice(1)) tone.frequency.exponentialRampToValueAtTime(value, time + at);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    for (const [at, value] of loud) gain.gain.linearRampToValueAtTime(value, time + at);
    tone.connect(gain).connect(to);
    tone.start(time);
    tone.stop(time + loud[loud.length - 1][0] + 0.02);
}

// ---------- the sounds ----------

export const recipes = {
    /** A hollow "tock". strength is from 0 to 1. */
    ball(out: Out, strength: number) {
        const pitch = 1080 * vary(0.025);
        const volume = 0.088 * strength ** 1.3;
        knock(out, pitch * 1.06, pitch, volume, 0.045);
        knock(out, pitch * 2.32, pitch * 2.28, volume * 0.35, 0.022);
        tick(out, 4200, 0.8, volume * 0.8, 0.007);
    },

    /** A springy little hop: a round tone that slides up and is gone. */
    grass(out: Out) {
        glide(out, "sine", [[0, 250], [0.17, 640]], [[0.012, 0.038], [0.09, 0.03], [0.2, 0]]);
        glide(out, "triangle", [[0, 500], [0.17, 1280]], [[0.012, 0.006], [0.16, 0]]);
    },

    /** Steam: strongest at first, then a faint hiss for as long as it rises. Returns a way to end it early. */
    coffee(out: Out, seconds: number) {
        const {source, filter, gain} = air(out, "bandpass", 3600, 0.55);
        const end = out.time + seconds;
        filter.frequency.setValueAtTime(2600, out.time);
        filter.frequency.linearRampToValueAtTime(4200, out.time + 0.9);
        gain.setValueAtTime(0, out.time);
        gain.linearRampToValueAtTime(0.019, out.time + 0.5);
        // It flutters a little, like real steam
        for (let t = 0.8; t < seconds - 1.5; t += 0.28) {
            const level = 0.019 * (0.25 + 0.75 * Math.exp(-(t - 0.5) / 1.6)) * vary(0.22);
            gain.linearRampToValueAtTime(level, out.time + t);
        }
        gain.linearRampToValueAtTime(0, end);
        source.stop(end + 0.05);
        return (now: number) => {
            gain.cancelScheduledValues(now);
            gain.setTargetAtTime(0, now, 0.06);
            source.stop(now + 0.4);
        };
    },

    /**
     * A soft "weee-ooo": one clear tone that is high while the chair is fast and sinks as it slows.
     * set follows the speed, in radians per second; stop ends it. Clicking many times never makes it
     * higher than a gentle note, and it gets quieter the longer and faster the chair is kept going.
     */
    chair({ctx, to, time}: Out) {
        const gain = ctx.createGain();
        gain.gain.value = 0;
        gain.connect(to);
        const tones = ([["sine", 1, 1], ["sine", 2, 0.05]] as const).map(([type, ratio, share]) => {
            const tone = ctx.createOscillator();
            const part = ctx.createGain();
            tone.type = type;
            tone.frequency.value = 190 * ratio;
            part.gain.value = share;
            tone.connect(part).connect(gain);
            tone.start(time);
            return {tone, ratio};
        });
        const set = (speed: number, now: number) => {
            // Levels off, so a faster chair is hardly any higher
            const pitch = 190 + 170 * (1 - Math.exp(-speed / 5));
            const tooFast = 1 + Math.max(0, speed - 8) / 5;
            const tooLong = 0.2 + 0.8 * Math.exp(-Math.max(0, now - time - 1.5) / 1.2);
            for (const {tone, ratio} of tones) tone.frequency.setTargetAtTime(pitch * ratio, now, 0.09);
            gain.gain.setTargetAtTime(0.018 * Math.min(1, speed / 4) * tooLong / tooFast, now, 0.1);
        };
        const stop = (now: number) => {
            gain.gain.setTargetAtTime(0, now, 0.05);
            for (const {tone} of tones) tone.stop(now + 0.4);
        };
        return {set, stop};
    },

    /** A crisp "bululu, bulu", each note higher than the last. When the lights go off, one that sinks. */
    pc(out: Out, on: boolean) {
        const notes = on ? [440, 523, 659, 784, 988] : [784, 587, 392];
        notes.forEach((pitch, i) => {
            const syllable = later(out, i * 0.066 + (i > 2 ? 0.05 : 0));
            // Quieter as they rise, as high notes sound louder
            const volume = 0.024 * (440 / pitch) ** 0.45;
            const slide: Curve = [[0, pitch * 0.8], [0.022, pitch * 1.06], [0.05, pitch]];
            glide(syllable, "triangle", slide, [[0.004, volume], [0.035, volume * 0.55], [0.095, 0]]);
            glide(syllable, "square", slide, [[0.003, volume * 0.14], [0.05, 0]]);
        });
    },

    /** One soft "sha" of leaves. */
    leaves(out: Out) {
        const {source, filter, gain} = air(out, "bandpass", 3400, 0.6);
        filter.frequency.setValueAtTime(3000, out.time);
        filter.frequency.linearRampToValueAtTime(4600, out.time + 0.09);
        filter.frequency.linearRampToValueAtTime(2600, out.time + 0.42);
        gain.setValueAtTime(0, out.time);
        gain.linearRampToValueAtTime(0.022, out.time + 0.07);
        gain.linearRampToValueAtTime(0.012, out.time + 0.17);
        gain.linearRampToValueAtTime(0, out.time + 0.45);
        source.stop(out.time + 0.5);
    },

    /** A breath of wind that crosses with the changing garden. */
    window(out: Out, seconds: number) {
        const {source, filter, gain} = air(out, "bandpass", 420, 0.9);
        const at = (share: number) => out.time + seconds * share;
        filter.frequency.setValueAtTime(380, out.time);
        filter.frequency.exponentialRampToValueAtTime(1300, at(0.45));
        filter.frequency.exponentialRampToValueAtTime(420, at(1.1));
        gain.setValueAtTime(0, out.time);
        gain.linearRampToValueAtTime(0.08, at(0.42));
        gain.linearRampToValueAtTime(0, at(1.1));
        source.stop(at(1.15));
    },
};

// ---------- playing them ----------

const volumes = new Map<Sound, GainNode>();

/** Gets the sound's own volume control ready. seconds is how long it will be heard. */
function open(sound: Sound, seconds: number): Out {
    const ctx = audioFor(seconds);
    let to = volumes.get(sound);
    if (!to) {
        to = ctx.createGain();
        to.gain.value = LOUDNESS.all * LOUDNESS[sound];
        to.connect(ctx.destination);
        volumes.set(sound, to);
    }
    return {ctx, to, time: ctx.currentTime + 0.005};
}

export const ballSound = (strength: number) => recipes.ball(open("ball", 1), strength);
export const grassSound = () => recipes.grass(open("grass", 1));

let lastBeep: GainNode | undefined;

/** A new click cuts the last one short, so they never pile up. */
export function pcSound(on: boolean) {
    const out = open("pc", 1);
    lastBeep?.gain.setTargetAtTime(0, out.time, 0.008);
    lastBeep = out.ctx.createGain();
    lastBeep.connect(out.to);
    recipes.pc({...out, to: lastBeep}, on);
}

/** The time before which no new rustle starts, however many plants are clicked. */
let rustleUntil = 0;

export function leavesSound() {
    const out = open("leaves", 1);
    if (out.time < rustleUntil) return;
    rustleUntil = out.time + 0.8;
    recipes.leaves(out);
}

export const windowSound = () => recipes.window(open("window", 2), 1.2);

let endSteam: ((now: number) => void) | undefined;

export function coffeeSound(seconds: number) {
    const out = open("coffee", seconds + 1);
    endSteam?.(out.time);
    endSteam = recipes.coffee(out, seconds);
}

let turning: ReturnType<typeof recipes.chair> | undefined;

/** Call on every frame while the chair turns, and once with 0 when it stops. */
export function chairSound(speed: number) {
    const out = open("chair", 1);
    if (speed > 0) {
        turning ??= recipes.chair(out);
        turning.set(speed, out.time);
    } else {
        turning?.stop(out.time);
        turning = undefined;
    }
}
