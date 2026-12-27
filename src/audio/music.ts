/**
 * Two original pieces, played live in the browser, so there is no audio file or licence.
 * The speaker plays a slow song with a tune, chords, bass and soft drums, on a loop.
 * The guitar in the room plays a fingerpicked piece, one phrase for each click.
 *
 * To use a recording for the speaker instead, keep startMusic and stopMusic and
 * have them play and pause an <audio loop> element.
 */
const VOLUME = 0.35;
/** How loud the speaker stays while the guitar is played over it. */
const UNDER_GUITAR = 0.28;

let context: AudioContext | null = null;
let speaker: GainNode;
let guitar: GainNode;
let reverb: ConvolverNode;
let noise: AudioBuffer;
let timer: ReturnType<typeof setInterval> | undefined;
let suspendTimer: ReturnType<typeof setTimeout> | undefined;
let playing = false;

const frequency = (note: number) => 440 * 2 ** ((note - 69) / 12);

// ---------- instruments ----------

const strings = new Map<number, AudioBuffer>();
/** How much each sample is blended with the next: more makes a duller string. High strings need less to keep ringing. */
const blend = (note: number) => (note > 64 ? 0.22 : 0.48);

/** Karplus-Strong: a burst of noise in a short loop that softens as it rings, like a real string. */
function pluckedString(ctx: BaseAudioContext, note: number) {
    const known = strings.get(note);
    if (known) return known;
    const rate = ctx.sampleRate;
    const buffer = ctx.createBuffer(1, Math.floor(rate * 3.2), rate);
    const data = buffer.getChannelData(0);
    const length = Math.floor(rate / frequency(note));
    const loop = new Float32Array(length);
    let soft = 0;
    for (let i = 0; i < length; i++) {
        soft += ((Math.random() * 2 - 1) - soft) * 0.42;
        loop[i] = soft;
    }
    // Even out the loudness, which would otherwise depend on the random burst.
    const middle = loop.reduce((sum, v) => sum + v, 0) / length;
    const loudness = Math.sqrt(loop.reduce((sum, v) => sum + (v - middle) ** 2, 0) / length);
    // Lose just enough on each pass for the note to fade over the right time.
    const mix = blend(note);
    const seconds = note > 64 ? 1.15 : 1.5;
    const softening = Math.sqrt(1 - 4 * mix * (1 - mix) * Math.sin((Math.PI * frequency(note)) / rate) ** 2);
    const keep = Math.min(0.99995, Math.exp(-1 / (seconds * frequency(note))) / softening);
    for (let i = 0; i < length; i++) loop[i] = ((loop[i] - middle) / loudness) * 0.24;
    for (let i = 0, at = 0; i < data.length; i++) {
        const after = (at + 1) % length;
        data[i] = loop[at] * Math.min(1, i / 60) * Math.min(1, (data.length - i) / 4000);
        loop[at] = (loop[at] * (1 - mix) + loop[after] * mix) * keep;
        at = after;
    }
    strings.set(note, buffer);
    return buffer;
}

function pluck(ctx: BaseAudioContext, out: AudioNode, note: number, time: number, volume: number, pan = 0) {
    const source = ctx.createBufferSource();
    source.buffer = pluckedString(ctx, note);
    // The loop is a whole number of samples, so correct the last bit of tuning here.
    const period = ctx.sampleRate / frequency(note);
    source.playbackRate.value = (Math.floor(period) + blend(note)) / period;
    const gain = ctx.createGain();
    gain.gain.value = volume;
    const side = ctx.createStereoPanner();
    side.pan.value = pan;
    source.connect(gain).connect(side).connect(out);
    source.start(time);
}

/** An electric piano: a round tone with a small bell at the start that fades first. */
function piano(ctx: BaseAudioContext, out: AudioNode, note: number, time: number, length: number, volume: number, pan = 0) {
    const pitch = frequency(note);
    const end = time + length + 0.5;
    const tone = ctx.createOscillator();
    tone.frequency.value = pitch;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(volume, time + 0.008);
    gain.gain.setTargetAtTime(volume * 0.3, time + 0.01, 0.9);
    gain.gain.setTargetAtTime(0, time + length, 0.12);
    for (const [ratio, depth, fade] of [[1, 0.9, 0.7], [14, 0.32, 0.06]]) {
        const bell = ctx.createOscillator();
        bell.frequency.value = pitch * ratio;
        const amount = ctx.createGain();
        amount.gain.setValueAtTime(pitch * depth, time);
        amount.gain.setTargetAtTime(pitch * depth * 0.08, time, fade);
        bell.connect(amount).connect(tone.frequency);
        bell.start(time);
        bell.stop(end);
    }
    const side = ctx.createStereoPanner();
    side.pan.value = pan;
    tone.connect(gain).connect(side).connect(out);
    tone.start(time);
    tone.stop(end);
}

function bass(ctx: BaseAudioContext, out: AudioNode, note: number, time: number, length: number) {
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(0.3, time + 0.015);
    gain.gain.setTargetAtTime(0.17, time + 0.02, 0.25);
    gain.gain.setTargetAtTime(0, time + length * 0.92, 0.05);
    for (const [type, volume] of [["sine", 1], ["triangle", 0.35]] as const) {
        const tone = ctx.createOscillator();
        tone.type = type;
        tone.frequency.value = frequency(note);
        const part = ctx.createGain();
        part.gain.value = volume;
        tone.connect(part).connect(gain);
        tone.start(time);
        tone.stop(time + length + 0.4);
    }
    gain.connect(out);
}

function drum(ctx: BaseAudioContext, out: AudioNode, kind: "kick" | "snare" | "hat", time: number, volume: number) {
    const gain = ctx.createGain();
    gain.connect(out);
    if (kind === "kick") {
        const tone = ctx.createOscillator();
        tone.frequency.setValueAtTime(120, time);
        tone.frequency.exponentialRampToValueAtTime(46, time + 0.09);
        gain.gain.setValueAtTime(volume, time);
        gain.gain.setTargetAtTime(0, time + 0.03, 0.07);
        tone.connect(gain);
        tone.start(time);
        tone.stop(time + 0.5);
        return;
    }
    const hiss = ctx.createBufferSource();
    hiss.buffer = noise;
    const filter = ctx.createBiquadFilter();
    filter.type = kind === "snare" ? "bandpass" : "highpass";
    filter.frequency.value = kind === "snare" ? 1900 : 7500;
    filter.Q.value = 0.6;
    gain.gain.setValueAtTime(volume, time);
    gain.gain.setTargetAtTime(0, time, kind === "snare" ? 0.055 : 0.018);
    hiss.connect(filter).connect(gain);
    hiss.start(time, Math.random() * 0.5, 0.4);
}

// ---------- the speaker's song ----------

type Line = [note: number, beats: number][];
const REST = 0;

/** Bass note, then the notes of the chord, as MIDI numbers. */
const CHORDS: Record<string, number[]> = {
    C: [48, 60, 64, 67, 71],
    Am: [45, 60, 64, 67, 69],
    Dm: [50, 60, 62, 65, 69],
    G: [43, 59, 62, 65, 69],
    Em: [40, 59, 62, 64, 67],
    F: [41, 60, 64, 65, 69],
    Fm: [41, 60, 63, 65, 68],
    A7: [45, 61, 64, 67, 71],
    C7: [48, 58, 64, 67, 70],
};

/** The main tune: a rising call, answered and brought home over eight bars. */
const TUNE: Line = [
    [REST, 0.5], [76, 0.5], [74, 0.5], [76, 0.5], [79, 1.5], [76, 0.5],
    [72, 1.5], [74, 0.5], [76, 2],
    [REST, 0.5], [74, 0.5], [72, 0.5], [74, 0.5], [77, 1.5], [74, 0.5],
    [71, 1.5], [72, 0.5], [74, 2],
    [REST, 0.5], [79, 0.5], [76, 0.5], [79, 0.5], [83, 1.5], [81, 0.5],
    [79, 1], [76, 1], [72, 2],
    [74, 1], [76, 0.5], [77, 0.5], [81, 1], [79, 0.5], [74, 0.5],
];
const OPEN_END: Line = [[76, 3], [REST, 1]];
const HOME_END: Line = [[72, 3], [REST, 1]];
/** The middle part climbs higher and turns wistful. */
const BRIDGE: Line = [
    [81, 1.5], [79, 0.5], [81, 1], [84, 1],
    [80, 1.5], [79, 0.5], [77, 2],
    [79, 1.5], [77, 0.5], [76, 1], [71, 1],
    [73, 1], [76, 1], [81, 2],
    [77, 1.5], [76, 0.5], [74, 1], [81, 1],
    [79, 1], [77, 0.5], [74, 0.5], [71, 2],
    [76, 3], [72, 1],
    [74, 1], [76, 0.5], [77, 0.5], [79, 2],
];
const VERSE = ["C", "Am", "Dm", "G", "Em", "Am", "Dm G", "C"];
const MIDDLE = ["F", "Fm", "Em", "A7", "Dm", "G", "C", "C7"];

interface Section {
    chords: string[];
    tune?: Line;
    lead?: "piano" | "guitar" | "both";
    drums: boolean;
}

const SONG: Section[] = [
    {chords: ["C", "Am", "Dm", "G"], drums: false},
    {chords: VERSE, tune: [...TUNE, ...OPEN_END], lead: "piano", drums: false},
    {chords: VERSE, tune: [...TUNE, ...HOME_END], lead: "piano", drums: true},
    {chords: MIDDLE, tune: BRIDGE, lead: "piano", drums: true},
    {chords: VERSE, tune: [...TUNE, ...HOME_END], lead: "both", drums: true},
    {chords: MIDDLE, tune: BRIDGE, lead: "guitar", drums: true},
    {chords: VERSE, tune: [...TUNE, ...HOME_END], lead: "both", drums: true},
    {chords: ["F", "G", "Em", "Am", "Dm", "G", "C", "C"], drums: false},
];

/** Seconds per beat. */
const BEAT = 60 / 82;
/** Off-beats come a little late, for a relaxed swing. */
const swing = (beat: number) => beat + (Math.abs((beat % 1) - 0.5) < 0.01 ? 0.09 : 0);

interface Hit {
    beat: number;
    play: (ctx: BaseAudioContext, out: AudioNode, time: number) => void;
}

function arrange() {
    const hits: Hit[] = [];
    let start = 0;
    for (const {chords, tune, lead, drums} of SONG) {
        chords.forEach((names, bar) => {
            const at = start + bar * 4;
            const halves = names.split(" ");
            const beats = 4 / halves.length;
            halves.forEach((name, i) => {
                const [root, ...notes] = CHORDS[name];
                const from = at + i * beats;
                // Bass: root, then a step up to the fifth
                hits.push({beat: from, play: (c, o, t) => bass(c, o, root, t, BEAT * (beats === 4 ? 2.4 : 1.8))});
                if (beats === 4) hits.push({beat: from + 2.5, play: (c, o, t) => bass(c, o, root + (root > 45 ? -5 : 7), t, BEAT * 1.4)});
                // Chords: a soft piano push, answered by picked guitar
                notes.forEach((note, n) => hits.push({beat: from, play: (c, o, t) => piano(c, o, note, t + n * 0.012, BEAT * beats * 0.85, 0.036, -0.25)}));
                const picks = beats === 4 ? [0.5, 1, 1.5, 2, 3, 3.5] : [0.5, 1, 1.5];
                picks.forEach((pick, n) => hits.push({
                    beat: from + pick, play: (c, o, t) => pluck(c, o, notes[[0, 2, 1, 3, 2, 1][n]], t, 0.15, 0.35),
                }));
            });
            if (!drums) return;
            for (const beat of [0, 2.5]) hits.push({beat: at + beat, play: (c, o, t) => drum(c, o, "kick", t, 0.42)});
            for (const beat of [1, 3]) hits.push({beat: at + beat, play: (c, o, t) => drum(c, o, "snare", t, 0.17)});
            for (let i = 0; i < 8; i++) hits.push({beat: at + i / 2, play: (c, o, t) => drum(c, o, "hat", t, i % 2 ? 0.035 : 0.055)});
        });
        let beat = start;
        for (const [note, beats] of tune ?? []) {
            const length = BEAT * beats;
            if (note && lead !== "guitar") hits.push({beat, play: (c, o, t) => piano(c, o, note, t, length * 0.95, 0.17, 0.05)});
            if (note && lead !== "piano") hits.push({beat, play: (c, o, t) => pluck(c, o, note - 12, t, lead === "both" ? 0.3 : 0.62, 0.1)});
            beat += beats;
        }
        start += chords.length * 4;
    }
    hits.sort((a, b) => a.beat - b.beat);
    return {hits, beats: start};
}

let song: ReturnType<typeof arrange> | undefined;
let songStart = 0;
let nextHit = 0;

/** Queues everything that sounds in the next second and a half. */
function schedule() {
    if (!context || !song) return;
    const now = context.currentTime;
    for (;;) {
        const hit = song.hits[nextHit];
        const time = songStart + swing(hit.beat) * BEAT;
        if (time > now + 1.5) return;
        // After a pause the clock has moved on, so shift the song and carry on from the same place.
        if (time < now - 0.2) {
            songStart += now + 0.1 - time;
            continue;
        }
        hit.play(context, speaker, Math.max(now, time + Math.random() * 0.008));
        nextHit++;
        if (nextHit === song.hits.length) {
            nextHit = 0;
            songStart += song.beats * BEAT;
        }
    }
}

// ---------- the guitar's piece ----------

const PICK_BEAT = 60 / 104;
/** Low to high: a bass note, its fifth or octave, and two inner strings. */
const SHAPES: Record<string, number[]> = {
    G: [43, 50, 59, 62],
    Em: [40, 47, 55, 59],
    C: [48, 52, 55, 60],
    D: [50, 57, 62, 66],
    Bm: [47, 54, 59, 62],
    Am: [45, 52, 57, 60],
};

/** Sixteen phrases of one bar each: the chord below and the tune on top. */
const PHRASES: { chord: string; tune: Line }[] = [
    {chord: "G", tune: [[71, 1], [74, 1], [79, 2]]},
    {chord: "Em", tune: [[78, 1], [76, 1], [71, 2]]},
    {chord: "C", tune: [[72, 1], [76, 1], [79, 1], [76, 1]]},
    {chord: "D", tune: [[74, 3], [69, 1]]},
    {chord: "G", tune: [[71, 1], [74, 1], [79, 1], [81, 1]]},
    {chord: "Bm", tune: [[83, 2], [78, 2]]},
    {chord: "C", tune: [[79, 1], [76, 1], [72, 1], [76, 1]]},
    {chord: "D", tune: [[74, 4]]},
    {chord: "Em", tune: [[79, 1.5], [78, 0.5], [76, 2]]},
    {chord: "Bm", tune: [[78, 1.5], [76, 0.5], [74, 2]]},
    {chord: "C", tune: [[76, 1], [74, 1], [72, 1], [67, 1]]},
    {chord: "G", tune: [[71, 2], [74, 2]]},
    {chord: "Am", tune: [[72, 1], [76, 1], [81, 2]]},
    {chord: "D", tune: [[79, 1], [78, 1], [76, 0.5], [74, 0.5], [69, 1]]},
    {chord: "G", tune: [[71, 1], [74, 1], [79, 2]]},
    {chord: "G", tune: [[67, 4]]},
];

let phrase = 0;
/** When the last queued phrase ends. */
let guitarEnd = 0;
let guitarTimer: ReturnType<typeof setTimeout> | undefined;

function playPhrase(ctx: BaseAudioContext, out: AudioNode, index: number, from: number) {
    const {chord, tune} = PHRASES[index];
    const human = () => Math.random() * 0.012;
    const [low, fifth, inner, high] = SHAPES[chord];
    [low, inner, high, inner, fifth, inner, high, inner].forEach((note, i) =>
        pluck(ctx, out, note, from + (i / 2) * PICK_BEAT + human(), i % 4 ? 0.2 : 0.42, -0.12));
    let time = from;
    for (const [note, beats] of tune) {
        pluck(ctx, out, note, time + human(), 1.15, 0.08);
        time += beats * PICK_BEAT;
    }
    // A last, slow strum to close the piece
    if (index === PHRASES.length - 1) [43, 50, 55, 59, 67].forEach((note, i) => pluck(ctx, out, note, time - PICK_BEAT * 2 + i * 0.05, 0.4));
    return time;
}

export const isGuitarPlaying = () => !!context && context.currentTime < guitarEnd;

/** Plays the next phrase. Clicking again before it ends lines up the one after, so the tune runs on. */
export function playGuitar() {
    const ctx = unlockAudio();
    clearTimeout(suspendTimer);
    const now = ctx.currentTime;
    // One phrase ahead is enough; more clicks would only pile up.
    if (guitarEnd - now > 4 * PICK_BEAT) return;
    guitarEnd = playPhrase(ctx, guitar, phrase, Math.max(now + 0.06, guitarEnd));
    phrase = (phrase + 1) % PHRASES.length;

    if (playing) fadeTo(ctx, UNDER_GUITAR, 0.5);
    clearTimeout(guitarTimer);
    guitarTimer = setTimeout(() => {
        if (playing) fadeTo(ctx, VOLUME, 2);
        else pauseLater(ctx, 3000);
    }, (guitarEnd - now + 0.4) * 1000);
}

// ---------- on and off ----------

/** Connects the instruments to the output. Also used to render the pieces for testing. */
function wire(ctx: BaseAudioContext) {
    const bus = (warmth: number, wet: number) => {
        const gain = ctx.createGain();
        const filter = ctx.createBiquadFilter();
        filter.type = "lowpass";
        filter.frequency.value = warmth;
        const send = ctx.createGain();
        send.gain.value = wet;
        gain.connect(filter).connect(limiter);
        filter.connect(send).connect(reverb);
        return gain;
    };
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -9;
    limiter.ratio.value = 6;
    limiter.connect(ctx.destination);

    // Room sound: noise that fades out over two seconds
    const room = ctx.createBuffer(2, ctx.sampleRate * 2, ctx.sampleRate);
    for (let channel = 0; channel < 2; channel++) {
        const data = room.getChannelData(channel);
        for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 3;
    }
    reverb = ctx.createConvolver();
    reverb.buffer = room;
    reverb.connect(limiter);
    noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const hiss = noise.getChannelData(0);
    for (let i = 0; i < hiss.length; i++) hiss[i] = Math.random() * 2 - 1;

    speaker = bus(4200, 0.16);
    speaker.gain.value = 0;
    guitar = bus(5200, 0.22);
    // Set by loudness measured without deep bass, as laptops and phones play it, to sit level with the speaker
    guitar.gain.value = 0.22;
}

/**
 * iPhones silence web audio while the ring switch is off, but not media such as videos.
 * Newer ones let a page say that it plays media. For older ones, a silent clip does the same.
 */
let silence: HTMLAudioElement | undefined;

function playAsMedia() {
    const session = (navigator as Navigator & { audioSession?: { type: string } }).audioSession;
    if (session) {
        session.type = "playback";
        return;
    }
    if (!/iPhone|iPad|iPod/.test(navigator.userAgent)) return;
    if (!silence) {
        const samples = 4000;
        const wav = new DataView(new ArrayBuffer(44 + samples));
        const text = (at: number, value: string) => [...value].forEach((c, i) => wav.setUint8(at + i, c.charCodeAt(0)));
        text(0, "RIFF");
        wav.setUint32(4, 36 + samples, true);
        text(8, "WAVEfmt ");
        wav.setUint32(16, 16, true);
        wav.setUint16(20, 1, true);
        wav.setUint16(22, 1, true);
        wav.setUint32(24, 8000, true);
        wav.setUint32(28, 8000, true);
        wav.setUint16(32, 1, true);
        wav.setUint16(34, 8, true);
        text(36, "data");
        wav.setUint32(40, samples, true);
        for (let i = 0; i < samples; i++) wav.setUint8(44 + i, 128);
        silence = new Audio(URL.createObjectURL(new Blob([wav], {type: "audio/wav"})));
        silence.loop = true;
    }
    silence.play().catch(() => {});
}

/** Phones only allow sound that starts inside a tap, so call this directly from the click. */
export function unlockAudio() {
    playAsMedia();
    context ??= setUp();
    void context.resume();
    return context;
}

function setUp() {
    const ctx = new AudioContext();
    wire(ctx);
    document.addEventListener("visibilitychange", () => {
        if (!playing) return;
        void (document.hidden ? ctx.suspend() : ctx.resume());
    });
    return ctx;
}

/** Sound effects need the audio on until this time. */
let neededUntil = 0;

function pauseLater(ctx: AudioContext, wait: number) {
    clearTimeout(suspendTimer);
    const delay = Math.max(wait, (neededUntil - ctx.currentTime) * 1000);
    suspendTimer = setTimeout(() => {
        void ctx.suspend();
        silence?.pause();
    }, delay);
}

/** The shared audio output, kept on for a sound effect of this many seconds. */
export function audioFor(seconds: number) {
    const ctx = context && context.state === "running" ? context : unlockAudio();
    neededUntil = Math.max(neededUntil, ctx.currentTime + seconds);
    if (!playing) pauseLater(ctx, (guitarEnd - ctx.currentTime + 3) * 1000);
    return ctx;
}

function fadeTo(ctx: AudioContext, volume: number, seconds: number) {
    const {gain} = speaker;
    gain.cancelScheduledValues(ctx.currentTime);
    gain.setValueAtTime(gain.value, ctx.currentTime);
    gain.linearRampToValueAtTime(volume, ctx.currentTime + seconds);
}

export function startMusic() {
    if (playing) return;
    playing = true;
    const ctx = unlockAudio();
    clearTimeout(suspendTimer);
    if (!song) {
        song = arrange();
        songStart = ctx.currentTime + 0.15;
    }
    schedule();
    timer = setInterval(schedule, 250);
    fadeTo(ctx, VOLUME, 0.8);
}

export function stopMusic() {
    if (!playing || !context) return;
    playing = false;
    clearInterval(timer);
    fadeTo(context, 0, 0.6);
    // Let a guitar phrase that is still playing finish first.
    pauseLater(context, Math.max(700, (guitarEnd - context.currentTime + 3) * 1000));
}

/** Renders a piece faster than real time, to check it without listening. */
export async function renderForTest(piece: "song" | "guitar", seconds: number) {
    const saved = [speaker, guitar, reverb, noise] as const;
    const ctx = new OfflineAudioContext(2, seconds * 44100, 44100);
    wire(ctx);
    if (piece === "song") {
        speaker.gain.value = VOLUME;
        for (const hit of arrange().hits) {
            const time = 0.1 + swing(hit.beat) * BEAT;
            if (time < seconds) hit.play(ctx, speaker, time);
        }
    } else {
        let at = 0.1;
        for (let i = 0; i < PHRASES.length; i++) at = playPhrase(ctx, guitar, i, at);
    }
    [speaker, guitar, reverb, noise] = saved;
    return ctx.startRendering();
}
