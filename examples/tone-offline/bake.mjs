/**
 * Offline audio bake → WAV for Remotion / FFmpeg / audio_features.
 *
 * Tone.Offline is the intended browser API (see bake-browser.html), but Tone's
 * Listener wraps AudioParams in a way node-web-audio-api + standardized-audio-context
 * reject ("param must be an AudioParam"). This script builds the same idea with a
 * native OfflineAudioContext graph so CI and Windows Node can bake without Chrome.
 *
 * Do not run Tone.Transport (or any live audio clock) inside Remotion frame workers.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { OfflineAudioContext } from "node-web-audio-api";
import wavefile from "wavefile";

const { WaveFile } = wavefile;

const __dirname = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = join(__dirname, "out");
const OUT = join(OUT_DIR, "bed.wav");
const DURATION = 3;
const SAMPLE_RATE = 48000;

function scheduleKick(ctx, time) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(140, time);
  osc.frequency.exponentialRampToValueAtTime(45, time + 0.12);
  gain.gain.setValueAtTime(0.0001, time);
  gain.gain.exponentialRampToValueAtTime(0.9, time + 0.002);
  gain.gain.exponentialRampToValueAtTime(0.0001, time + 0.28);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(time);
  osc.stop(time + 0.3);
}

function scheduleChord(ctx, freqs, time, dur, level = 0.12) {
  for (const f of freqs) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.value = f;
    gain.gain.setValueAtTime(0.0001, time);
    gain.gain.exponentialRampToValueAtTime(level, time + 0.05);
    gain.gain.setValueAtTime(level * 0.7, time + dur * 0.5);
    gain.gain.exponentialRampToValueAtTime(0.0001, time + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(time);
    osc.stop(time + dur + 0.05);
  }
}

const ctx = new OfflineAudioContext(1, Math.floor(SAMPLE_RATE * DURATION), SAMPLE_RATE);

scheduleChord(ctx, [130.81, 196.0, 311.13], 0, 1.2); // C3 G3 Eb4
scheduleChord(ctx, [116.54, 174.61, 293.66], 1.25, 1.2); // Bb2 F3 D4
for (let i = 0; i < 6; i++) {
  scheduleKick(ctx, i * 0.5);
}

const buffer = await ctx.startRendering();
const channel = buffer.getChannelData(0);
const pcm = new Int16Array(channel.length);
for (let i = 0; i < channel.length; i++) {
  const s = Math.max(-1, Math.min(1, channel[i]));
  pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
}

const wav = new WaveFile();
wav.fromScratch(1, SAMPLE_RATE, "16", pcm);
mkdirSync(OUT_DIR, { recursive: true });
writeFileSync(OUT, wav.toBuffer());
console.log(`wrote ${OUT} (${DURATION}s, ${SAMPLE_RATE} Hz)`);
console.log("Mount with <Audio src={staticFile('…')} /> or mix via addmusic.py");
console.log("Browser Tone.Offline: open bake-browser.html (see README)");
