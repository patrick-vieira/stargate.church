import * as THREE from "three";
import { sorteio } from "./base.mjs";

export function criarDetritos(cena) {
  const sorte = sorteio(780);
  const geometria = new THREE.IcosahedronGeometry(1, 0);
  const material = new THREE.MeshStandardMaterial({ flatShading: true, roughness: 1 });
  const tons = ["#b5a491", "#d7c4a5", "#9a8b83", "#e1d6bc", "#776d6e"];
  const pedras = Array.from({ length: 67 }, (_, i) => {
    const angulo = sorte() * Math.PI * 2;
    const raio = .63 + sorte() * .32;
    const x = Math.cos(angulo) * raio;
    const y = Math.sin(angulo) * raio;
    const escala = i < 16 ? .005 + sorte() ** 2 * .019 : .0018 + sorte() * .004;
    return { x, y, z: -19.8 - sorte() * 3, dx: 0, dy: 0, escala, giro: sorte() * 7 };
  });
  const malha = new THREE.InstancedMesh(geometria, material, pedras.length);
  malha.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  malha.frustumCulled = false;
  pedras.forEach((_, i) => malha.setColorAt(i, new THREE.Color(tons[i % tons.length])));
  cena.add(malha);
  const molde = new THREE.Object3D();

  function atualizar(camera, largura, altura, cursor, dt, reduzido) {
    let emMovimento = false;
    const raio = Math.min(158, largura * .29);
    const fator = reduzido ? 1 : 1 - Math.exp(-dt * (cursor ? 10 : 2.7));
    pedras.forEach((pedra, i) => {
      const x = (1 + pedra.x) * largura / 2;
      const y = (1 - pedra.y) * altura / 2;
      const a = cursor ? x - cursor.x : 0;
      const b = cursor ? y - cursor.y : 0;
      const distancia = Math.hypot(a, b);
      const impulso = cursor && distancia < raio ? (1 - distancia / raio) ** 1.3 * Math.min(85, largura * .19) : 0;
      const dx = distancia ? a / distancia * impulso : impulso;
      const dy = distancia ? b / distancia * impulso : 0;
      pedra.dx += (dx - pedra.dx) * fator;
      pedra.dy += (dy - pedra.dy) * fator;
      emMovimento ||= Math.hypot(dx - pedra.dx, dy - pedra.dy) > .04;
      molde.position.set(
        (pedra.x + pedra.dx * 2 / largura) * camera.right + camera.position.x,
        (pedra.y - pedra.dy * 2 / altura) * camera.top + camera.position.y,
        pedra.z
      );
      molde.rotation.set(pedra.giro * .7, pedra.giro, i);
      const escala = pedra.escala * camera.right * 2.85;
      molde.scale.set(escala, escala * .72, escala * .8);
      molde.updateMatrix();
      malha.setMatrixAt(i, molde.matrix);
    });
    malha.instanceMatrix.needsUpdate = true;
    return emMovimento;
  }
  return { atualizar, pedras };
}
