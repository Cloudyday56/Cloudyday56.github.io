/**
 * Background music made in the browser: a slow fingerpicked nylon guitar over
 * soft pads. It never repeats exactly, and there is no audio file or licence.
 *
 * To use a recording instead, keep startMusic and stopMusic and have them play
 * and pause an <audio loop> element.
 */
const BEAT = 60 / 66;
const VOLUME = 0.5;

/** Bass note, then three upper notes, as MIDI numbers. */
const CHORDS = [
    [48, 64, 67, 71], // Cmaj7
    [45, 60, 64, 67], // Am7
    [41, 60, 64, 69], // Fmaj7
    [43, 59, 62, 69], // G6/9
    [40, 59, 62, 67], // Em7
    [45, 60, 64, 71], // Am9
    [50, 60, 65, 69], // Dm7
    [43, 60, 62, 65], // G7sus4
];
/** Which chord note each half beat plays: thumb, index, middle, ring. */
const PATTERNS = [[0, 1, 2, 3, 2, 1, 2, 1], [0, 2, 1, 3, 1, 2, 3, 2], [0, 1, 3, 2, 1, 2, 1, 3]];
const MELODY = [72, 74, 76, 79, 81, 84];

let context: AudioContext | null = null;
let output: GainNode;
let reverb: ConvolverNode;
let timer: ReturnType<typeof setInterval> | undefined;
let suspendTimer: ReturnType<typeof setTimeout> | undefined;
let nextTime = 0;
let step = 0;
let playing = false;
const strings = new Map<number, AudioBuffer>();

const frequency = (note: number) => 440 * 2 ** ((note - 69) / 12);

/** Karplus-Strong: a burst of noise in a short loop that softens as it rings, like a real string. */
function pluckedString(ctx: AudioContext, note: number) {
    const known = strings.get(note);
    if (known) return known;
    const rate = ctx.sampleRate;
    const buffer = ctx.createBuffer(1, Math.floor(rate * 3.2), rate);
    const data = buffer.getChannelData(0);
    const period = rate / frequency(note);
    const length = Math.floor(period);
    const loop = new Float32Array(length);
    let soft = 0;
    for (let i = 0; i < length; i++) {
        soft += ((Math.random() * 2 - 1) - soft) * 0.42;
        loop[i] = soft;
    }
    const keep = 0.9975 - Math.max(0, note - 60) * 0.00008;
    for (let i = 0, at = 0; i < data.length; i++) {
        const after = (at + 1) % length;
        data[i] = loop[at] * Math.min(1, i / 60) * Math.min(1, (data.length - i) / 4000);
        loop[at] = (loop[at] * 0.52 + loop[after] * 0.48) * keep;
        at = after;
    }
    strings.set(note, buffer);
    return buffer;
}

function pluck(ctx: AudioContext, note: number, time: number, volume: number, pan: number) {
    const source = ctx.createBufferSource();
    source.buffer = pluckedString(ctx, note);
    // The loop is a whole number of samples, so correct the last bit of tuning here.
    const period = ctx.sampleRate / frequency(note);
    source.playbackRate.value = Math.floor(period) / period;
    const gain = ctx.createGain();
    gain.gain.value = volume;
    const side = ctx.createStereoPanner();
    side.pan.value = pan;
    source.connect(gain).connect(side);
    side.connect(output);
    side.connect(reverb);
    source.start(time);
}

function pad(ctx: AudioContext, notes: number[], time: number, duration: number) {
    for (const note of notes) {
        const tone = ctx.createOscillator();
        tone.type = "triangle";
        tone.frequency.value = frequency(note);
        tone.detune.value = Math.random() * 8 - 4;
        const gain = ctx.createGain();
        gain.gain.setValueAtTime(0, time);
        gain.gain.linearRampToValueAtTime(0.011, time + duration * 0.4);
        gain.gain.linearRampToValueAtTime(0, time + duration * 1.25);
        tone.connect(gain).connect(reverb);
        tone.start(time);
        tone.stop(time + duration * 1.3);
    }
}

function schedule() {
    const ctx = context;
    if (!ctx) return;
    // Skip ahead after a pause instead of rushing to catch up.
    if (nextTime < ctx.currentTime) nextTime = ctx.currentTime + 0.1;
    while (nextTime < ctx.currentTime + 1.5) {
        const inBar = step % 8;
        const bar = Math.floor(step / 8);
        const chord = CHORDS[bar % CHORDS.length];
        const pattern = PATTERNS[Math.floor(bar / 4) % PATTERNS.length];
        const human = () => Math.random() * 0.018;
        if (inBar === 0) pad(ctx, chord.slice(1), nextTime, BEAT * 4);
        const voice = pattern[inBar];
        pluck(ctx, chord[voice], nextTime + human(), (voice === 0 ? 0.5 : 0.26) + Math.random() * 0.08, voice * 0.14 - 0.2);
        // A few high notes that come and go, resting every other line
        if (Math.floor(bar / 4) % 2 === 1 && inBar % 2 === 0 && Math.random() < 0.42) {
            pluck(ctx, MELODY[Math.floor(Math.random() * MELODY.length)], nextTime + human(), 0.2, 0.3);
        }
        nextTime += (BEAT / 2) * (inBar % 2 ? 0.94 : 1.06);
        step++;
    }
}

function setUp() {
    const ctx = new AudioContext();
    output = ctx.createGain();
    output.gain.value = 0;
    const warmth = ctx.createBiquadFilter();
    warmth.type = "lowpass";
    warmth.frequency.value = 3400;
    output.connect(warmth).connect(ctx.destination);

    // Room sound: noise that fades out over two seconds
    const room = ctx.createBuffer(2, ctx.sampleRate * 2, ctx.sampleRate);
    for (let channel = 0; channel < 2; channel++) {
        const data = room.getChannelData(channel);
        for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 3;
    }
    reverb = ctx.createConvolver();
    reverb.buffer = room;
    const wet = ctx.createGain();
    wet.gain.value = 0.35;
    reverb.connect(wet).connect(output);

    document.addEventListener("visibilitychange", () => {
        if (!playing) return;
        void (document.hidden ? ctx.suspend() : ctx.resume());
    });
    return ctx;
}

function fadeTo(ctx: AudioContext, volume: number, seconds: number) {
    const {gain} = output;
    gain.cancelScheduledValues(ctx.currentTime);
    gain.setValueAtTime(gain.value, ctx.currentTime);
    gain.linearRampToValueAtTime(volume, ctx.currentTime + seconds);
}

export function startMusic() {
    if (playing) return;
    playing = true;
    context ??= setUp();
    clearTimeout(suspendTimer);
    void context.resume();
    schedule();
    timer = setInterval(schedule, 250);
    fadeTo(context, VOLUME, 1.5);
}

export function stopMusic() {
    if (!playing || !context) return;
    playing = false;
    clearInterval(timer);
    fadeTo(context, 0, 0.6);
    const ctx = context;
    suspendTimer = setTimeout(() => void ctx.suspend(), 700);
}
