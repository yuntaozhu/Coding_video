/**
 * Spelling → mouth id (presenter + CJK particle heuristics).
 * Latin + common Chinese particles; other Han uses a stable animatic hash.
 */

const MOUTH_IDS = [
  'closed',
  'smile',
  'wide',
  'narrow',
  'round',
  'teeth',
  'rest',
] as const;

export type MouthId = (typeof MOUTH_IDS)[number];

const CHAR_MAP: Record<string, MouthId> = {
  a: 'wide',
  o: 'wide',
  e: 'narrow',
  i: 'narrow',
  y: 'narrow',
  u: 'round',
  w: 'round',
  s: 'teeth',
  t: 'teeth',
  c: 'teeth',
  z: 'teeth',
  m: 'rest',
  b: 'rest',
  p: 'rest',
};

/** Common CJK particles / onomatopoeia → mouth (kids captions). */
const CJK_MOUTH: Record<string, MouthId> = {
  啊: 'wide',
  呀: 'wide',
  哈: 'wide',
  大: 'wide',
  啦: 'wide',
  哦: 'wide',
  喔: 'wide',
  噢: 'wide',
  嗯: 'rest',
  呣: 'rest',
  唔: 'rest',
  呜: 'round',
  乎: 'round',
  呼: 'round',
  咦: 'narrow',
  嘻: 'narrow',
  咪: 'narrow',
  唧: 'narrow',
  嘶: 'teeth',
  嗤: 'teeth',
  嘿: 'smile',
  呵: 'smile',
};

const HAN = /[\u3400-\u9fff\uf900-\ufaff]/;

function isHan(ch: string): boolean {
  return HAN.test(ch);
}

function mouthFromHan(ch: string): MouthId {
  if (CJK_MOUTH[ch]) return CJK_MOUTH[ch];
  // Stable animatic variety (not phonetic accuracy)
  const bucket = ch.codePointAt(0)! % 4;
  return (['wide', 'narrow', 'round', 'smile'] as const)[bucket];
}

export function mouthFromChar(ch: string): MouthId {
  if (isHan(ch)) return mouthFromHan(ch);
  const c = ch.toLowerCase();
  if (!/[a-z]/.test(c)) return 'closed';
  return CHAR_MAP[c] ?? 'smile';
}

/** Dominant mouth for a whole word (last vowel / last mapped Han wins). */
export function mouthFromText(word: string): MouthId {
  const chars = [...word].filter((ch) => /[A-Za-z]/.test(ch) || isHan(ch));
  if (!chars.length) return 'closed';
  let last: MouthId = 'smile';
  let lastVowel: MouthId | null = null;
  for (const ch of chars) {
    const m = mouthFromChar(ch);
    last = m;
    if (/[aeiou]/i.test(ch) || '啊呀哈哦喔噢啦'.includes(ch)) lastVowel = m;
    if ('咦嘻咪'.includes(ch)) lastVowel = m;
    if ('呜乎呼'.includes(ch)) lastVowel = m;
  }
  return lastVowel ?? last;
}

/**
 * Estimate per-token mouth timeline from plain script (no audio).
 * Splits on whitespace; CJK runs without spaces are chunked by char groups of 2.
 */
export function mouthCuesFromScript(
  text: string,
  opts: { startFrame?: number; charFrames?: number } = {},
): { at: number; dur: number; mouth: MouthId; word: string }[] {
  const start = opts.startFrame ?? 0;
  const per = Math.max(1, opts.charFrames ?? 3);
  const raw = text.trim();
  if (!raw) return [];

  const tokens: string[] = [];
  if (/\s/.test(raw)) {
    tokens.push(...raw.split(/\s+/).filter(Boolean));
  } else if ([...raw].some(isHan)) {
    const chars = [...raw];
    for (let i = 0; i < chars.length; i += 2) {
      tokens.push(chars.slice(i, i + 2).join(''));
    }
  } else {
    tokens.push(...raw.split(/\s+/).filter(Boolean));
  }

  const cues: { at: number; dur: number; mouth: MouthId; word: string }[] = [];
  let f = start;
  for (const w of tokens) {
    const mouth = mouthFromText(w);
    const units = Math.max(
      1,
      [...w].filter((ch) => /[A-Za-z]/.test(ch) || isHan(ch)).length,
    );
    const dur = Math.max(per, units * per);
    cues.push({ at: f, dur, mouth, word: w });
    f += dur + 2;
  }
  return cues;
}
