# Controle pelo Olhar

Programa para Windows que deixa uma pessoa **sem movimento dos braços** usar o computador
só com os olhos, usando uma **webcam comum**.

- Uma **piscada longa** (olho fechado por cerca de meio segundo) abre uma grade sobre a tela.
- Você olha para o quadrado onde está o que quer clicar e pisca: ele é **ampliado**.
- Depois de 3 etapas, a piscada **clica** ali (1 piscada = clique esquerdo, 2 = direito).
- Piscadas normais, do dia a dia, são ignoradas.

Funciona em qualquer programa: navegador, WhatsApp, YouTube etc.

---

## O que você precisa

- Windows 10 ou 11
- Uma webcam (a do notebook serve)
- Internet na primeira vez (para baixar o que o programa usa)

---

## Instalação passo a passo

### 1. Instale o Python 3.12

Abra o **PowerShell** (menu Iniciar → digite "PowerShell") e cole:

```powershell
winget install Python.Python.3.12
```

### 2. Instale o Visual C++ da Microsoft

Sem ele, o programa não abre (erro "DLL load failed"). No mesmo PowerShell:

```powershell
winget install Microsoft.VCRedist.2015+.x64
```

Se aparecer uma janela pedindo permissão de administrador, clique em **Sim**.

### 3. Baixe o programa

No GitHub, clique no botão verde **Code → Download ZIP**.
Extraia o ZIP numa pasta fixa, por exemplo `Documentos\controle-pelo-olhar`.

(Ou, se você usa git: `git clone https://github.com/Boifuba/ai-ai-ai-ai-eyes.git`)

### 4. Primeira execução

Dentro da pasta, dê dois cliques em **`iniciar.bat`**.

Na primeira vez ele:
- prepara o programa e baixa as bibliotecas (leva alguns minutos, deixe a janela aberta);
- cria dois ícones na sua **Área de Trabalho**:
  - **Olhar**: abre o programa (é o de uso diário);
  - **Olhar - Refazer calibracao**: só para quando mudar a câmera ou a posição da pessoa.

### 5. Libere a câmera (se aparecer um ícone de câmera riscada)

Se no lugar do rosto aparecer uma **câmera riscada**, a câmera está bloqueada:
- aperte a **tecla da câmera** do notebook (em notebooks ASUS costuma ser **F10** ou **Fn + F10**);
- ou, em **Configurações → Privacidade e segurança → Câmera**, ative
  **"Permitir que aplicativos da área de trabalho acessem a câmera"**.

### 6. Calibração (só uma vez)

Na primeira vez abre a tela da câmera:
1. Confira se o **rosto inteiro** aparece, com os **olhos contornados em verde**, e se a luz está "boa".
2. Clique em **CALIBRAR**.
3. Olhe fixo para cada **ponto vermelho** até ele sumir (13 pontos), sem mexer a cabeça.
4. Depois, olhe para os **5 pontos verdes** de conferência.

A calibração fica salva. Nas próximas vezes, o ícone **Olhar** já abre direto.

---

## Como usar

| O que fazer | O que acontece |
|---|---|
| Piscada normal, rápida | Nada |
| Fechar os olhos ~meio segundo | Abre a grade / amplia o quadrado aceso |
| Na última etapa: 1 piscada longa | **Clique esquerdo** no quadrado aceso |
| Na última etapa: 2 piscadas longas seguidas | **Clique direito** |
| Fechar os olhos ~2 segundos (bipe) | Cancela a grade, ou liga/desliga o **stand-by** |

**Para quem cuida (teclado e mouse):**
- **F12**: fecha o programa, de qualquer lugar.
- **Pause/Break**: liga/desliga o stand-by.
- Mexer no mouse ou touchpad solta o controle por alguns segundos.

O programa também entra em **stand-by sozinho** quando não encontra os olhos (a pessoa saiu da
frente da câmera) ou quando a cabeça está virada para outro lugar.

---

## Dicas para funcionar melhor

- **Webcam centralizada**, na altura dos olhos, a uns 50–70 cm do rosto.
- **Luz de frente para o rosto.** Evite janela ou lâmpada atrás da pessoa.
- Depois de calibrar, **mantenha a mesma posição**. Se mudar bastante (outra cadeira, outra
  altura da cama), use o ícone **Olhar - Refazer calibracao**.
- Óculos com reflexo atrapalham; tente ajustar o ângulo para tirar o brilho.

## Limitações (sendo honesto)

Uma webcam comum não tem precisão para mirar direto num ícone: mesmo olhando fixo, o olhar
estimado varia uns 3 cm na tela. Por isso o programa usa a **grade com zoom**. Para quem vai usar
todos os dias, um rastreador ocular de verdade (como o **Tobii Eye Tracker 5**) com o
**Controle com os olhos** do próprio Windows 11 é bem mais rápido e preciso.

---

## Ajustes (`config.json`)

| Opção | Para que serve |
|---|---|
| `modo` | `"grade"` (padrão) ou `"cursor"` (o mouse segue o olho; experimental) |
| `piscada_minima_s` | Tempo mínimo de olho fechado para contar. Se clicar sozinho, aumente (ex.: `0.5`) |
| `janela_entre_piscadas_s` | Tempo máximo entre as 2 piscadas do clique direito |
| `pausar_fechando_olhos_s` | Tempo de olhos fechados para cancelar / stand-by |
| `cabeca_limite` | Quanto a cabeça pode sair da posição da calibração antes do stand-by |
| `registrar_olhar` | Grava dados de uso (só números, nenhuma imagem) na pasta `registros` |
| `sons` | Liga/desliga os bipes |

## Problemas comuns

- **"DLL load failed"**: falta o Visual C++ (passo 2).
- **Câmera riscada / rosto não encontrado**: passo 5.
- **"O controle pelo olhar ja esta aberto"**: já existe uma cópia rodando; feche com **F12**.
- **Clica sozinho**: aumente `piscada_minima_s` no `config.json`.
