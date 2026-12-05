/**
 * Offline Rapier step. Writes public/sim.json for Remotion to sample by frame.
 * Do not step Rapier inside the Remotion render process.
 */
import RAPIER from "@dimforge/rapier3d-compat";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const FPS = 30;
const FRAMES = 90;
const OUT = join(__dirname, "public", "sim.json");

await RAPIER.init();

const gravity = { x: 0.0, y: -9.81, z: 0.0 };
const world = new RAPIER.World(gravity);

const ground = RAPIER.ColliderDesc.cuboid(8.0, 0.2, 8.0);
world.createCollider(ground);

const bodies = [];
for (let i = 0; i < 8; i++) {
  const body = world.createRigidBody(
    RAPIER.RigidBodyDesc.dynamic().setTranslation(
      (i % 4) * 0.55 - 0.8,
      2.2 + Math.floor(i / 4) * 0.7,
      0,
    ),
  );
  world.createCollider(RAPIER.ColliderDesc.ball(0.22), body);
  bodies.push(body);
}

const frames = [];
const dt = 1 / FPS;
for (let f = 0; f < FRAMES; f++) {
  world.step();
  frames.push({
    t: Number((f / FPS).toFixed(4)),
    bodies: bodies.map((b) => {
      const t = b.translation();
      return {
        x: Number(t.x.toFixed(4)),
        y: Number(t.y.toFixed(4)),
        z: Number(t.z.toFixed(4)),
      };
    }),
  });
}

mkdirSync(dirname(OUT), { recursive: true });
const doc = {
  version: 1,
  engine: "rapier3d-compat",
  fps: FPS,
  frames,
};
writeFileSync(OUT, JSON.stringify(doc, null, 2) + "\n", "utf8");
console.log(`wrote ${OUT} (${FRAMES} frames, ${bodies.length} bodies)`);
