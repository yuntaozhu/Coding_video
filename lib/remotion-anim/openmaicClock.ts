/**
 * Play an OpenMAIC classroom the way the classroom plays:
 * one speech action at a time, spotlight on the element it names.
 * Picture beats only supply the frame ranges. The line on screen comes from actions.
 */

export type OpenMaicAction = {
  id?: string;
  type?: string;
  text?: string;
  elementId?: string;
  content?: string;
};

export type OpenMaicScene = {
  id: string;
  type?: string;
  actions?: OpenMaicAction[];
  playback?: {
    question?: string;
    build_goal?: string;
  };
  content?: {
    type?: string;
    questions?: { question?: string; commentPrompt?: string }[];
  };
};

export type OpenMaicBeat = {
  id: string;
  from: number;
  dur: number;
  scene_id?: string;
  scene_type?: string;
};

export type OpenMaicCue = {
  sceneId: string;
  sceneType: string;
  text: string;
  elementId?: string;
  question?: string;
  goal?: string;
};

function questionOf(scene: OpenMaicScene): string {
  const fromQuiz = scene.content?.questions?.[0]?.question?.trim();
  return fromQuiz || scene.playback?.question?.trim() || '';
}

function goalOf(scene: OpenMaicScene): string {
  const fromQuiz = scene.content?.questions?.[0]?.commentPrompt?.trim();
  return fromQuiz || scene.playback?.build_goal?.trim() || '';
}

function spotlightOf(scene: OpenMaicScene): string | undefined {
  const spot = (scene.actions ?? []).find((action) => action.type === 'spotlight' && action.elementId);
  return spot?.elementId;
}

/** The speech (or quiz question) that should be on screen at this frame. */
export function activeOpenMaicCue(
  frame: number,
  beats: OpenMaicBeat[],
  scenes: OpenMaicScene[],
): OpenMaicCue | null {
  const beat = beats.find((item) => frame >= item.from && frame < item.from + item.dur);
  if (!beat?.scene_id) return null;
  const scene = scenes.find((item) => item.id === beat.scene_id);
  if (!scene) return null;
  const sceneType = scene.type || beat.scene_type || 'slide';
  const question = questionOf(scene);
  const goal = goalOf(scene);
  if (sceneType === 'quiz' || sceneType === 'pbl') {
    return {
      sceneId: scene.id,
      sceneType,
      text: question,
      elementId: spotlightOf(scene),
      question,
      goal,
    };
  }
  const speeches = (scene.actions ?? []).filter((action) => action.type === 'speech' && action.text?.trim());
  if (!speeches.length) return null;
  const group = beats.filter((item) => item.scene_id === scene.id);
  const start = group[0]?.from ?? beat.from;
  const last = group[group.length - 1] ?? beat;
  const span = Math.max(1, last.from + last.dur - start);
  const index = Math.min(
    speeches.length - 1,
    Math.max(0, Math.floor(((frame - start) / span) * speeches.length)),
  );
  const line = speeches[index];
  return {
    sceneId: scene.id,
    sceneType,
    text: (line?.text || '').trim(),
    elementId: spotlightOf(scene),
    question,
    goal,
  };
}
