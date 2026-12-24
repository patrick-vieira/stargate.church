import * as THREE from "three";
import { sorteio } from "./base.mjs";

export const cor3 = hex => new THREE.Color(hex).toArray();

export function criarPapel() {
  const lado = 128;
  const ruido = new Uint8Array(lado * lado * 4);
  const sorte = sorteio(73);
  for (let i = 0; i < ruido.length; i += 4) {
    const tom = 210 + sorte() * 45;
    ruido.set([tom, tom, tom, 255], i);
  }
  const textura = new THREE.DataTexture(ruido, lado, lado);
  textura.wrapS = textura.wrapT = THREE.RepeatWrapping;
  textura.magFilter = THREE.LinearFilter;
  textura.minFilter = THREE.LinearMipmapLinearFilter;
  textura.generateMipmaps = true;
  textura.needsUpdate = true;

  const papel = new THREE.MeshStandardMaterial({
    roughness: 0.85, vertexColors: true, side: THREE.DoubleSide
  });
  papel.onBeforeCompile = shader => {
    shader.uniforms.grao = { value: textura };
    shader.vertexShader = "varying vec2 vPapel;\n" + shader.vertexShader.replace(
      "#include <begin_vertex>",
      "#include <begin_vertex>\nvPapel = position.xy + position.zz * vec2(.37,.81);"
    );
    shader.fragmentShader = "varying vec2 vPapel; uniform sampler2D grao;\n" +
      shader.fragmentShader.replace("#include <color_fragment>",
        "#include <color_fragment>\ndiffuseColor.rgb *= texture2D(grao, vPapel * .72).r;");
  };
  return papel;
}
