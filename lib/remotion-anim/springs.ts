/**
 * Named Remotion spring configs by mood (cartoon-story-craft).
 * ζ ≈ damping / (2 * sqrt(stiffness * mass)); see motion-craft.md.
 */
export type SpringMoodConfig = {
  damping: number;
  stiffness: number;
  mass: number;
};

export const springMoods = {
  /** Knock, sticker, wag — playful underdamped */
  playful: { damping: 11, stiffness: 120, mass: 1 },
  /** Pop, lock click */
  snappy: { damping: 14, stiffness: 170, mass: 0.9 },
  /** Camera glide, wipe */
  buttery: { damping: 18, stiffness: 90, mass: 1 },
  /** Heavy prop fall */
  heavy: { damping: 14, stiffness: 80, mass: 1.35 },
  /** Settled UI / premium land */
  settled: { damping: 20, stiffness: 100, mass: 1 },
} as const satisfies Record<string, SpringMoodConfig>;

export type SpringMood = keyof typeof springMoods;
