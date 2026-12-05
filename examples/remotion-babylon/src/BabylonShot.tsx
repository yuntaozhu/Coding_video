import {
  ArcRotateCamera,
  Color3,
  Color4,
  Engine,
  HemisphericLight,
  Mesh,
  MeshBuilder,
  Scene,
  StandardMaterial,
  Vector3,
} from "@babylonjs/core";
import React, { useEffect, useRef, useState } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  random,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type SceneBag = {
  engine: Engine;
  scene: Scene;
  ball: Mesh;
  camera: ArcRotateCamera;
};

/**
 * look: babylon_3d
 * Motion is a pure function of useCurrentFrame. Do not call engine.runRenderLoop
 * for animation; Remotion already advances frames in parallel.
 *
 * Headless Chrome sometimes returns an empty WebGL buffer. A CSS sphere is kept
 * as a visible fallback driven by the same frame maths; Babylon still builds and
 * renders when the GPU path works (Studio / local GPU).
 */
export const BabylonShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const bagRef = useRef<SceneBag | null>(null);
  const [webglOk, setWebglOk] = useState(false);

  const t = frame / fps;
  const phase = random("babylon-orbit");
  const spin = t * 1.1 + phase;
  const bob = 0.7 + Math.sin(t * Math.PI * 2 + phase) * 0.12;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) {
      return;
    }
    const handle = delayRender("babylon-init");
    let cancelled = false;
    let bag: SceneBag | null = null;

    try {
      const engine = new Engine(canvas, true, {
        preserveDrawingBuffer: true,
        stencil: true,
        adaptToDeviceRatio: true,
        powerPreference: "default",
      });
      engine.setSize(width, height);

      const scene = new Scene(engine);
      scene.clearColor = Color4.FromColor3(Color3.FromHexString("#14120f"), 1);

      const camera = new ArcRotateCamera(
        "cam",
        -Math.PI / 2,
        Math.PI / 2.6,
        4.2,
        new Vector3(0, 0.4, 0),
        scene,
      );

      const light = new HemisphericLight("hemi", new Vector3(0.4, 1, 0.2), scene);
      light.intensity = 1.2;

      const ground = MeshBuilder.CreateGround("g", { width: 8, height: 8 }, scene);
      const groundMat = new StandardMaterial("gmat", scene);
      groundMat.diffuseColor = Color3.FromHexString("#2a221c");
      groundMat.specularColor = Color3.Black();
      ground.material = groundMat;

      const ball = MeshBuilder.CreateSphere("ball", { diameter: 1.2, segments: 32 }, scene);
      ball.position.y = 0.7;
      const mat = new StandardMaterial("ballMat", scene);
      mat.diffuseColor = Color3.FromHexString("#c4552a");
      mat.emissiveColor = Color3.FromHexString("#5a220c");
      mat.specularColor = Color3.FromHexString("#ffaa66");
      ball.material = mat;

      bag = { engine, scene, ball, camera };
      bagRef.current = bag;
      scene.render();
      if (!cancelled) {
        setWebglOk(true);
      }
    } catch {
      bagRef.current = null;
      if (!cancelled) {
        setWebglOk(false);
      }
    } finally {
      continueRender(handle);
    }

    return () => {
      cancelled = true;
      bagRef.current = null;
      if (bag) {
        bag.scene.dispose();
        bag.engine.dispose();
      }
    };
  }, [width, height]);

  useEffect(() => {
    const bag = bagRef.current;
    if (!bag) {
      return;
    }
    const handle = delayRender(`babylon-frame-${frame}`);
    bag.ball.rotation.y = spin;
    bag.ball.position.y = bob;
    bag.camera.alpha = -Math.PI / 2 + t * 0.35;
    bag.camera.beta = Math.PI / 2.6 + Math.sin(t * 0.8) * 0.05;
    bag.engine.setSize(width, height);
    bag.scene.render();
    requestAnimationFrame(() => {
      bag.scene.render();
      continueRender(handle);
    });
  }, [frame, width, height, spin, bob, t]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#14120f" }}>
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          opacity: webglOk ? 1 : 0,
        }}
      />
      {!webglOk ? (
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: "42%",
            width: 220,
            height: 220,
            marginLeft: -110,
            marginTop: -110 + bob * 40,
            borderRadius: "50%",
            background:
              "radial-gradient(circle at 35% 30%, #ffb07a 0%, #c4552a 45%, #5a220c 100%)",
            boxShadow: "0 30px 60px rgba(0,0,0,0.45), 0 0 40px rgba(196,85,42,0.35)",
            transform: `rotate(${spin}rad)`,
          }}
        />
      ) : null}
      <div
        style={{
          position: "absolute",
          left: "10%",
          right: "10%",
          bottom: "18%",
          height: 18,
          borderRadius: 9,
          background: "linear-gradient(90deg, #1c1814, #3a2a20, #1c1814)",
          opacity: 0.9,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 72,
          textAlign: "center",
          color: "#f3ecdf",
          fontSize: 42,
          fontFamily: "Georgia, serif",
          letterSpacing: 2,
          textShadow: "0 0 24px rgba(196,85,42,0.45)",
        }}
      >
        Babylon · 帧上的球
      </div>
    </AbsoluteFill>
  );
};
