# Estúdio: como nasce um filme

O código dos filmes em 3D: o motor, o mundo da Hera, as naves e a montagem. Nada daqui vai para o site (`.dockerignore`), e no git só entra texto e código: malhas, voz, vídeos e imagens moram na pasta de dados.

«Plano» é um trecho sem corte. O primeiro filme (Hera, 89,7 s, 20 planos) ainda não está terminado nem no ar.

## Preparar

Precisa de Node, ffmpeg, um navegador Chrome ou Chromium e o `puppeteer-core` já instalados. Copie `configuracao.exemplo.json` para `configuracao.local.json` (fora do git) e ponha os seus caminhos. A variável de ambiente vale mais que o arquivo; caminho relativo no arquivo parte de `estudio/`.

| Chave | Variável | O que é | Sem ela |
|---|---|---|---|
| `navegador` | `ESTUDIO_NAVEGADOR` | o executável do navegador | obrigatória |
| `puppeteer` | `ESTUDIO_PUPPETEER` | a pasta do `puppeteer-core` | obrigatória |
| `fontes` | `ESTUDIO_FONTES` | a pasta das fontes das letras | obrigatória |
| `dados` | `ESTUDIO_DADOS` | a pasta de dados, fora do git | obrigatória, a não ser que as cinco abaixo sejam ditas |
| `malhas` | `ESTUDIO_MALHAS` | as malhas do mundo | `<dados>/malhas/hera` |
| `voz` | `ESTUDIO_VOZ` | narração e tempos | `<dados>/<filme>/voz` |
| `videos` | `ESTUDIO_VIDEOS` | cenas filmadas | `<dados>/<filme>/videos` |
| `saidas` | `ESTUDIO_SAIDAS` | o que a montagem gera | `<dados>/<filme>/saidas` |
| `trava` | `ESTUDIO_TRAVA` | a trava de gravação | `<dados>/gravacao.lock` |

Outros ajustes do navegador: `ANGLE` (padrão `gl-egl`; `vulkan` onde o padrão não abre o WebGL), `SEM_GPU=1`, `EXTRA` (mais argumentos).

Os comandos abaixo rodam de dentro de `estudio/`.

    bash mundos/hera/esculpir.sh                 # malhas (cerca de 40 s de máquina)
    bash mundos/hera/esculpir.sh faixa rasante   # chão de perto de uma rota
    node exemplo/provar.mjs                      # abre o exemplo e diz se houve erro

**Uma gravação pesada por vez** (qualquer quadro em 1920):

    flock -w 580 "$(node configuracao.mjs trava)" timeout 580 <comando>

## O que há na pasta

| Pasta | O que é |
|---|---|
| `motor/` | serve a qualquer filme: câmera e lente, página, servidor, navegador, matemática, papel e a biblioteca 3D |
| `mundos/hera/` | Dimorphos, Didymos, o fio dourado, as faixas e os quadros de prova |
| `naves/` | a sonda Hera (`hera/`) e a DART (`dart.mjs`) |
| `exemplo/` | uma cena pronta com o mundo da Hera |
| `montagem/` | `montar.mjs` e `medir.mjs` |
| `projeto/` | o formato do `projeto.json`, o conversor, o validador e as revisões |
| `filmes/<filme>/` | o filme em dados: `planos.json`, `anotacoes.json` e o `projeto.json` gerado |

O que em `motor/` e `montagem/` ainda serve só à Hera:
- `motor/papel.mjs`: a textura, a luz e as cores servem a tudo; a deformação do golpe (`DEFORMA`, usada por `materialPapel`) é da batida da Hera.
- `montagem/medir.mjs`: os instantes do golpe e dos volumes e os grupos de planos da medida de cor são do corte da Hera.

As cenas filmadas do filme da Hera (batida, sonda, cratera) ainda não estão no repositório.

## O motor

Cada quadro é a média de N fotos (lente, tempo, luz): foco, borrão e sombra macia saem juntos. A cena entrega `{ camera, lente, atualizar(t, centro), duracao }` e, se quiser: `obturador` (número ou função do tempo, lido antes da primeira foto), `amostras(t)`, `exposicao(t)`, `fundo`, `rastro`, `foto`, `luzes`. Para mundos em escalas diferentes no mesmo quadro: `passes: [{ cena, camera?, esc, perto, longe, luzes }]`. O quadro depende só do tempo: dá para voltar, pausar e repetir.

`pagina(criarCena, { mapa })` liga a cena à página, que aceita `?parado`, `?l=` (largura), `?n=` (fotos), `?mapa=` e `?simples`.

## Uma cena nova do mundo da Hera

`filmes/hera/minha-cena/index.html`:

```html
<canvas></canvas><script type="module">import { criarCena } from "./cena.mjs"; import { pagina } from "../../../motor/pagina.mjs"; pagina(criarCena);</script>
```

`filmes/hera/minha-cena/cena.mjs`:

```js
import { mundo } from "../../../mundos/hera/mundo.mjs";

export async function criarCena(tela) {
  const m = (await mundo(tela)).ceu();                  // céu, sol e os dois asteroides
  await m.dimorphos("antes"); await m.didymos({ rumo: [-1, 0, 0] }); m.sol([-.55, .62, .42]);
  m.caminho([[0, 0, 8], [1, 0, 6], [2, 0, 4]]);         // o fio dourado (.cabeca de 0 a 1 desenha a linha)
  return m.pronta({ duracao: 6, obturador: 1 / 50,
    cada: t => ({ pos: [0, 0, 9 - t], alvo: [0, 0, 0], fov: 35 }) });
}
```

O servidor é o de `mundos/hera/servir.mjs` (`servirHera`): entrega `estudio/` e as malhas da pasta de dados. Quadros parados: `node mundos/hera/provas/tirar.mjs 640 12 <pasta> rente` (nomes em `provas/quadros.mjs`).

| Peça | Chamada |
|---|---|
| Dimorphos | `await m.dimorphos("antes")` ou `("depois")`; `{ longe: true }` usa a pele leve |
| Chão de perto | `await m.dimorphos("depois", { faixa: "rasante" })` |
| Didymos | `await m.didymos({ rumo })`; a distância é fixa |
| Sol e céu | `m.sol([x,y,z])`, um por cena; `m.ceu()` |
| Caminho dourado | `m.caminho(pontos)` e `m.orbita()` |
| Borda tracejada | `await m.borda()` |
| O que se solta | `await m.soltos({ rota })` e `await m.golpe({ t0 })` |
| Fechar a cena | `m.pronta({ duracao, cada: t => ({ pos, alvo, cima, fov, foco, abertura, sol }) })` |

**Faixa nova:** escreva `mundos/hera/faixas/<nome>.json` com `{ rota: [[x,y,z],…], depois, folga }` (posições da câmera) e rode `bash mundos/hera/esculpir.sh faixa <nome>`. As pedras que tocariam a câmera saem do caminho. `adiante` é quanto a pele passa de cada ponta da rota.

**Eixos e escala:** Z aponta para a face atingida, Y é o eixo curto; `local(v)` e `daBatida(p)` convertem. 1 unidade = 40,84 m (`medidas.json`, nas malhas): Dimorphos 151 m, Didymos 730 m, centros a 1.189 m.

**Regras embutidas:** a sombra segue a câmera em dois alcances; nada esmaece com a distância; a lente limita o desfoque do que está perto; o que se solta anda em linha reta e velocidade constante.

**Naves:** `naves/hera/nave.mjs` é a sonda em metros (`criarNave`, `uniformesNave`, `BOCAS`, `TRIO`; a luz é de `luz.mjs`); `naves/dart.mjs` devolve a DART em listas de posição e cor (`dart()`, `FRENTE`, `M`).

## Montagem

    node montagem/montar.mjs                      # o filme inteiro (cerca de 1 min)
    node montagem/montar.mjs --so=6A              # um plano, sem som, para teste
    node montagem/montar.mjs --sem-letras "$(node configuracao.mjs saidas)/trabalho/sem-letras.mp4"
    node montagem/medir.mjs                       # depois dos dois acima: medidas.md e folha de quadros

`--filme=<nome>` escolhe o filme (padrão `hera`). Rodar de novo dá o mesmo arquivo. A montagem lê o projeto (veja abaixo) e só começa se ele for aceito; `--final` exige origem e licença, `--so-comandos` mostra os comandos sem rodar. O `medir.mjs` ainda lê o `planos.json`. No projeto, vídeo é relativo a `videos`, voz a `voz` e a fonte das letras a `fontes`.

**Trocar um cartão por uma cena pronta:** grave a cena com a duração exata do plano (`ini` e `fim`, em quadros); apague o bloco `cartao` e escreva `"arquivo": "<pasta>/<cena>.mp4", "trecho": [0, N], "ganho_db": -7` (N = `fim` − `ini`; na Hera: batida 0, sonda −7, cratera −3). Para a cor da cratera, some `"cor": "cratera"`. Depois, converta de novo. O gravador de cenas ainda não está no repositório: até ele entrar, o plano fica com o cartão liso ou recebe um MP4 gravado por outro meio, na duração exata.

**Fonte das letras:** o site usa a Fraunces (`static/fonts/fraunces/`, em `woff2`). O ffmpeg 7.1 usado aqui **lê** esse `woff2` no `drawtext`. O corte da Hera continua na Playfair Display, dita em `letras.fonte`; trocar é decisão de quem decide o produto.

Som: voz a −18 LUFS, sem música, limitador em −3 dBFS. Uma pessoa precisa ouvir.

## O filme num arquivo: `projeto.json`

`projeto { versao, revisao, id, titulo, marca, fps, formatos, fatos, ativos, cenas }`

- Cada cena: `id`, `inicio` e `duracao` em segundos, `motor`, `conteudo`, `som`, `textos` e `falas`. Os tempos de dentro da cena partem do começo dela.
- Motores: `arquivo` (`ativo`, `trecho`, `cor`) e `cartao` (`frase`, `azul`, `ficha`). `codigo3d` é só um nome reservado.
- Texto e fala citam `fatos` ou levam `"nao_afirma": true` (pergunta, crédito).
- Ativo: `pasta` (`videos` ou `voz`), `arquivo`, `sha256`, `origem`, `licenca`, `autor`. A fonte das letras fica em `marca.letras` e ainda não é conferida.

**Converter** (junta o `planos.json` ao `anotacoes.json`, que traz fatos, falas e procedência, e soma os arquivos):

    node projeto/converter.mjs --filme=hera

**Validar** (diz todos os erros de uma vez):

    node projeto/validar.mjs --filme=hera [--final]

**Salvar uma revisão:** edite uma cópia e diga de qual revisão partiu (0 é o `projeto.json`).

    node projeto/salvar.mjs --filme=hera --de=0 --autor=<quem> --frase="o que mudou" editado.json

Cada salvamento é um arquivo novo em `filmes/<filme>/revisoes/` (fora do git). Se já houver revisão mais nova, nada é salvo. A montagem usa a mais nova; converter de novo não passa por cima dela.

Testes: `node --test projeto/*.test.mjs`.

## Os passos de um filme, em ordem

| Passo | Entra → sai | Quem aprova | Erro que já custou (ou quase) |
|---|---|---|---|
| 1. Conferir os fatos, cada um com fonte, link, data e trecho literal | a matéria → lista de fatos | editorial | Nenhuma página dava a profundidade da cratera: não escrever «rasa» |
| 2. Roteiro por cenas: narração, imagem, letras, som | fatos → roteiro | quem decide o produto | O roteiro abria a lua oca, e oco também é afirmação sem fonte |
| 3. Voz por cena, com o tempo de cada palavra | roteiro → `cena-N.wav`, `tempos.json`, legenda | uma pessoa ouve | A voz seguiu sem ninguém ouvir |
| 4. Decupagem plano a plano, com o tempo vindo da voz | roteiro, tempos → tabela e fichas | não definido | Uma cratera aparecia 29 s antes da voz |
| 5. Quadros-chave parados em 1920 | fichas → PNG | leitor de fora (uma IA sem contexto) e depois quem decide o produto | A «pergunta» parecia duas luas batendo |
| 6. Pedir a aprovação, com quadros, prévias e leituras | quadros → «pode animar» ou ajuste | quem decide o produto | nenhum registrado |
| 7. Prévia curta em movimento, para quem não leu o roteiro | quadro aprovado → prévia | leitor de fora e quem decide o produto | A régua se lia como desvio de rota, não como volta mais curta |
| 8. Filmar a cena final, uma cena pesada por vez, pela trava | prévia → MP4 | quem decide o produto | A sonda parecia frear: câmera a 0,90 da velocidade da nave |
| 9. Montar; falta cena? entra um cartão liso no lugar | cenas, voz, `planos.json` → `projeto.json` (`node projeto/converter.mjs --filme=hera`) → MP4 | quem decide o produto vê antes de publicar | O corte de trabalho saiu com fonte diferente da do site |
| 10. Som: voz a −18 LUFS, fundos por cena | montagem → som final | uma pessoa ouve | Pico em +0,1 dBFS |
| 11. Conferir cortes, volumes e cor (`medir.mjs`); reler os fatos no dia de publicar | filme → `medidas.md`, folha | editorial | Fato «por medir» envelhece |

Publicar fora do site pede sempre o sim de quem decide o produto.

## Dez regras aprendidas

1. Mostre a quem não leu o roteiro.
2. Uma dúvida pede um só corpo em movimento.
3. Desenho também afirma.
4. Não mostre antes da voz.
5. Não deixe a câmera quase acompanhar a nave.
6. Um fio só, igual em todas as cenas.
7. Fixe o tempo de exposição antes da primeira foto do quadro.
8. Peça nova usa sorteio próprio, para o resto não mudar de lugar.
9. Meça a cor antes e depois.
10. Monte cedo, com cartões: o tempo do filme fica fixo antes das cenas existirem.
