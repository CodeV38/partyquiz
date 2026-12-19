let audioCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!audioCtx) audioCtx = new Ctor();
  if (audioCtx.state === "suspended") {
    audioCtx.resume().catch(() => undefined);
  }
  return audioCtx;
}

export function soundEnabled(): boolean {
  return localStorage.getItem("pq_sound_enabled") !== "0";
}

export function setSoundEnabled(enabled: boolean): void {
  localStorage.setItem("pq_sound_enabled", enabled ? "1" : "0");
}

export function playTone(frequency: number, duration = 0.12, type: OscillatorType = "sine", volume = 0.08, delay = 0): void {
  const ctx = getCtx();
  if (!ctx) return;
  const start = ctx.currentTime + delay;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(frequency, start);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(volume, start + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(start);
  osc.stop(start + duration + 0.03);
}

export function playJoin(): void {
  playTone(520, 0.1, "triangle", 0.06);
  playTone(780, 0.12, "triangle", 0.06, 0.09);
}

export function playTick(): void {
  playTone(880, 0.06, "square", 0.035);
}

export function playBuzz(): void {
  playTone(220, 0.18, "sawtooth", 0.09);
  playTone(330, 0.22, "sawtooth", 0.08, 0.1);
}

export function playReveal(): void {
  playTone(523, 0.12, "triangle", 0.06);
  playTone(659, 0.12, "triangle", 0.06, 0.11);
  playTone(784, 0.16, "triangle", 0.06, 0.22);
}

export function playSelect(): void {
  playTone(660, 0.08, "sine", 0.05);
}

export function playFinal(): void {
  [392, 523, 659, 784, 1047].forEach((note, i) =>
    playTone(note, i === 4 ? 0.85 : 0.24, "triangle", 0.09, i * 0.14));
}

export function playMiss(): void {
  playTone(330, 0.14, "triangle", 0.07);
  playTone(196, 0.24, "triangle", 0.07, 0.12);
}
