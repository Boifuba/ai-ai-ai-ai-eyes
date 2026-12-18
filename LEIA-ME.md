# Controle pelo olhar

Move o mouse do Windows para onde a pessoa olha, usando a webcam, e clica com piscadas.
Funciona em qualquer programa: navegador, WhatsApp, YouTube, etc.

## Como usar

1. Instale o **Python 3.12** (uma vez só): `winget install Python.Python.3.12`
2. Dê dois cliques em **`iniciar.bat`**. Na primeira vez ele instala o que precisa (alguns minutos).
3. Vai aparecer a **calibração**: a pessoa olha fixo para cada ponto vermelho até ele sumir (13 pontos, ~30 s).
4. Pronto: o cursor segue o olhar. A calibração fica salva para as próximas vezes.

## Comandos com os olhos

| O que fazer | Resultado |
|---|---|
| Piscada normal, rápida | Nada (é ignorada) |
| Fechar os olhos por ~meio segundo e abrir | **Clique esquerdo** |
| Fazer isso 2 vezes seguidas | **Clique direito** |
| Fazer isso 3 vezes seguidas | **Clique duplo** |
| Fechar os olhos ~2 s (toca um bipe) | Entra no **stand-by** (o mouse fica livre). Fazer de novo volta ao controle |

## Stand-by automático e como fechar

- **Olhos não encontrados por 1 s** (saiu da frente da câmera, virou o rosto): entra em stand-by sozinho e
  volta sozinho quando os olhos aparecem de novo.
- **Alguém mexeu no mouse ou touchpad**: o programa solta o cursor por 4 segundos.
- **F12** fecha o programa de qualquer lugar, mesmo com outra janela na frente.
- **Pause/Break** liga e desliga o stand-by pelo teclado.

Cada piscada que conta faz um "tic". O cursor fica parado enquanto a pessoa pisca,
e o clique acontece onde ela estava olhando antes de fechar os olhos.

Para o cuidador, na janelinha da câmera (canto inferior direito): **C** recalibra, **P** pausa, **Q** fecha.

## Dicas para ficar mais preciso

- **Webcam logo abaixo ou acima da tela, centralizada, na altura dos olhos**, a uns 50–70 cm do rosto.
- **Luz no rosto** (de frente). Evite janela ou lâmpada atrás da pessoa.
- Óculos com reflexo atrapalham; se possível, ajuste o ângulo para tirar o brilho das lentes.
- Se a pessoa mudar de posição na cama/cadeira, refaça a calibração (olhos fechados 5 s).
- Com webcam comum, a precisão fica em torno de 2 a 4 cm na tela. Ajuda deixar o zoom do
  Windows em 150% ou mais (Configurações > Tela > Escala) para os botões ficarem maiores.

## Ajustes (`config.json`)

- `piscada_minima_s` / `piscada_maxima_s`: quanto tempo o olho precisa ficar fechado para contar como clique.
  Se estiver clicando sozinho, aumente o mínimo (ex.: 0.5).
- `janela_entre_piscadas_s`: tempo máximo entre as piscadas de um clique direito/duplo.
- `duas_piscadas`: `"direito"` (clique direito) ou `"duplo"` (clique duplo).
- `zona_morta_px`: aumente se o cursor estiver tremendo; diminua se estiver "travando".
- `suavizacao_min_cutoff`: menor = cursor mais estável e mais lento.
- `olho_fechado_proporcao`: se olhar para baixo estiver contando como piscada, diminua (ex.: 0.45).

## Abrir sozinho quando o Windows ligar

Aperte `Win + R`, digite `shell:startup`, e coloque lá um **atalho** para o `iniciar.bat`.
