import * as THREE from "three";
import { partes } from "./modelo.mjs";
import { criarPapel } from "./papel.mjs";

export function criarNave() {
  const modelo = partes(criarPapel());
  const grupo = new THREE.Group();
  grupo.rotation.order = "YXZ";
  grupo.add(modelo.corpo);

  const prato = new THREE.Group();
  prato.position.set(0, .02, .86);
  prato.add(modelo.antena);
  grupo.add(prato);

  const asas = [1, -1].map(lado => {
    const eixo = new THREE.Group();
    eixo.position.x = lado * .83;
    eixo.add(modelo.braco(lado));
    grupo.add(eixo);
    const paineis = [];
    const pregas = [.05, -.11, .09];
    for (const [i, prega] of pregas.entries()) {
      const painel = new THREE.Group();
      painel.position.x = lado * (i ? 1.56 : .55);
      painel.rotation.set(lado * (i ? .087 : .044), lado * prega, 0);
      painel.add(modelo.painel(lado, i));
      (paineis.at(-1) ?? eixo).add(painel);
      paineis.push(painel);
    }
    eixo.rotation.x = -.19;
    return eixo;
  });

  grupo.updateMatrixWorld(true);
  const ancorar = (peca, posicao, normal) => ({
    peca,
    posicao: peca.worldToLocal(new THREE.Vector3(...posicao)),
    normal: new THREE.Vector3(...normal),
  });
  const limites = objeto => {
    const caixas = [];
    objeto.traverse(malha => {
      if (!malha.isMesh) return;
      malha.geometry.computeBoundingBox();
      caixas.push({ malha, caixa: malha.geometry.boundingBox });
    });
    return caixas;
  };
  const conves = new THREE.Box3();
  const vertices = modelo.corpo.geometry.attributes.position;
  const vertice = new THREE.Vector3();
  for (let i = 0; i < vertices.count; i++) {
    vertice.fromBufferAttribute(vertices, i);
    if (vertice.y >= .84) conves.expandByPoint(vertice);
  }
  return {
    grupo,
    enquadramentos: {
      repouso: limites(grupo),
      antena: limites(prato),
      instrumentos: [{ malha: modelo.corpo, caixa: conves }],
      asas: asas.flatMap(limites),
    },
    pontos: {
      antena: ancorar(prato, [0, .02, 1], [0, 0, 1]),
      instrumentos: ancorar(modelo.corpo, [0, 1.1, -.2], [0, 1, 0]),
      asas: ancorar(asas[0], [3.7, 0, 0], [0, 0, 1]),
    },
  };
}
