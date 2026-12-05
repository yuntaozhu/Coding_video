declare module "troika-three-text" {
  import { Mesh } from "three";

  export class Text extends Mesh {
    text: string;
    font: string;
    fontSize: number;
    anchorX: string | number;
    anchorY: string | number;
    color: number | string;
    sync(callback?: () => void): void;
    dispose(): void;
    textRenderInfo: { glyphBounds?: ArrayLike<number> } | null;
  }

  export function preloadFont(
    options: { font?: string | null; characters?: string },
    callback?: () => void,
  ): void;
}
