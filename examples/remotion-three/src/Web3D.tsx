import { RoundedBox } from "@react-three/drei";
import { useThree } from "@react-three/fiber";
import { Bloom, EffectComposer } from "@react-three/postprocessing";
import { ThreeCanvas } from "@remotion/three";
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  random,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import * as THREE from "three";
import { Text } from "troika-three-text";

const TITLE = "帧上的光";

const VERT = `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const FRAG = `
uniform float uTime;
varying vec2 vUv;
void main() {
  vec2 g = abs(fract(vUv * 14.0 + vec2(0.0, uTime * 0.12)) - 0.5);
  float line = smoothstep(0.045, 0.0, min(g.x, g.y));
  vec3 col = mix(vec3(0.07, 0.06, 0.05), vec3(0.85, 0.42, 0.18), line);
  gl_FragColor = vec4(col, 1.0);
}
`;

function GridBackdrop() {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const uTime = frame / fps;
  const ref = useRef<THREE.ShaderMaterial>(null);
  if (ref.current) {
    ref.current.uniforms.uTime.value = uTime;
  }
  return (
    <mesh position={[0, 0, -2]}>
      <planeGeometry args={[14, 8]} />
      <shaderMaterial
        ref={ref}
        uniforms={{ uTime: { value: uTime } }}
        vertexShader={VERT}
        fragmentShader={FRAG}
      />
    </mesh>
  );
}

function fontUrl(): string {
  const path = staticFile("fonts/NotoSansSC-title.ttf");
  if (typeof window !== "undefined" && path.startsWith("/")) {
    return `${window.location.origin}${path}`;
  }
  return path;
}

function Title() {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const phase = random("title");
  const y = Math.sin((frame / fps + phase) * Math.PI) * 0.05;
  const [handle] = useState(() => delayRender("troika-title"));
  const mesh = useMemo(() => new Text(), []);
  const advance = useThree((state) => state.advance);
  const font = fontUrl();

  useEffect(() => {
    mesh.text = TITLE;
    mesh.font = font;
    mesh.fontSize = 0.7;
    mesh.anchorX = "center";
    mesh.anchorY = "middle";
    mesh.color = "#f3ecdf";
    mesh.frustumCulled = false;
    mesh.sync(() => {
      const bounds = mesh.textRenderInfo?.glyphBounds;
      if (!bounds || bounds.length === 0) {
        throw new Error(`troika drew no glyphs from ${font}`);
      }
      // The font worker fills the glyphs after this frame's first draw.
      advance(0);
      continueRender(handle);
    });
  }, [mesh, handle, font, advance]);

  return <primitive object={mesh} position={[0, 0.35 + y, 0.4]} />;
}

function Pedestal() {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const turn = (frame / fps) * 0.35;
  return (
    <RoundedBox
      args={[1.6, 0.14, 0.5]}
      radius={0.04}
      smoothness={4}
      position={[0, -0.72, 0.1]}
      rotation={[0, turn, 0]}
    >
      <meshStandardMaterial color="#c4552a" />
    </RoundedBox>
  );
}

export const Web3D: React.FC = () => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#14120f" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 45, position: [0, 0.15, 4.2] }}
      >
        <ambientLight intensity={0.45} />
        <directionalLight position={[3, 4, 5]} intensity={1.2} />
        <GridBackdrop />
        <Title />
        <Pedestal />
        <EffectComposer>
          <Bloom intensity={0.65} luminanceThreshold={0.35} mipmapBlur />
        </EffectComposer>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
