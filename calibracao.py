"""Calibracao: a pessoa olha para pontos na tela e o programa aprende para onde ela esta olhando."""
import time
import numpy as np
import cv2

from olhar import MapaTela, SuavizaFeatures

JANELA = "Calibracao"

# 13 pontos: grade 3x3 + 4 intermediarios (em fracao da tela)
PONTOS = [
    (0.5, 0.5),
    (0.06, 0.06), (0.5, 0.06), (0.94, 0.06),
    (0.94, 0.5), (0.94, 0.94), (0.5, 0.94),
    (0.06, 0.94), (0.06, 0.5),
    (0.28, 0.28), (0.72, 0.28), (0.72, 0.72), (0.28, 0.72),
]

TEMPO_ACOMODAR = 0.9   # segundos para o olho chegar no ponto
TEMPO_COLETA = 1.5     # segundos coletando amostras


def _texto(img, msg, y, escala=1.0):
    (tw, _), _ = cv2.getTextSize(msg, cv2.FONT_HERSHEY_SIMPLEX, escala, 2)
    cv2.putText(img, msg, ((img.shape[1] - tw) // 2, y), cv2.FONT_HERSHEY_SIMPLEX,
                escala, (230, 230, 230), 2, cv2.LINE_AA)


OLHO_DIR = (33, 160, 158, 133, 153, 144)
OLHO_ESQ = (362, 385, 387, 263, 373, 380)


def _botao(img, ret, texto, cor):
    x0, y0, x1, y1 = ret
    cv2.rectangle(img, (x0, y0), (x1, y1), cor, -1)
    cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255), 2)
    (tw, th), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 1.3, 3)
    cv2.putText(img, texto, ((x0 + x1 - tw) // 2, (y0 + y1 + th) // 2), cv2.FONT_HERSHEY_SIMPLEX,
                1.3, (255, 255, 255), 3, cv2.LINE_AA)


def _dentro(p, ret):
    return p is not None and ret[0] <= p[0] <= ret[2] and ret[1] <= p[1] <= ret[3]


def tela_enquadramento(ler_medida, obter_frame, largura, altura, automatico=False):
    """Mostra a camera ao vivo, com os olhos marcados e o nivel de luz.

    Volta True quando clicam em CALIBRAR (ou, se automatico, quando o rosto aparece por 1 s),
    False se clicam em SAIR / apertam ESC.
    """
    clique = {"pos": None}
    cv2.setMouseCallback(JANELA, lambda ev, x, y, *_: clique.update(pos=(x, y)) if ev == cv2.EVENT_LBUTTONUP else None)
    tela = np.zeros((altura, largura, 3), np.uint8)
    visto_desde = None
    while True:
        m = ler_medida()
        frame, pontos = obter_frame()
        agora = time.time()
        visto_desde = (visto_desde or agora) if m is not None else None

        tela[:] = 20
        _texto(tela, "Ajuste a camera: o rosto inteiro na imagem, olhos marcados em verde e luz no rosto.",
               50, 0.9)
        pw = int(largura * 0.5)
        ph, py = 10, 80
        if frame is not None:
            ph = int(pw * frame.shape[0] / frame.shape[1])
            ph = min(ph, altura - 330)
            pw = int(ph * frame.shape[1] / frame.shape[0])
            vis = frame.copy()
            if pontos is not None:
                for idx in (OLHO_DIR, OLHO_ESQ):
                    pts = np.array([pontos[i] for i in idx], np.int32)
                    cv2.polylines(vis, [pts], True, (0, 255, 0), 2, cv2.LINE_AA)
                for i in (468, 473):
                    cv2.circle(vis, (int(pontos[i][0]), int(pontos[i][1])), 4, (0, 255, 255), -1)
            px = (largura - pw) // 2
            tela[py:py + ph, px:px + pw] = cv2.resize(cv2.flip(vis, 1), (pw, ph))

            brilho = float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean())
            if brilho < 60:
                luz, cor_luz = "Luz: FRACA - acenda uma luz de frente para o rosto", (0, 80, 255)
            elif brilho > 200:
                luz, cor_luz = "Luz: FORTE DEMAIS", (0, 160, 255)
            else:
                luz, cor_luz = "Luz: boa", (0, 220, 0)
        else:
            luz, cor_luz = "Sem imagem da camera", (0, 0, 255)

        y = py + ph + 45
        if m is None:
            rosto, cor_rosto = "Rosto: NAO ENCONTRADO (se aparecer um icone de camera riscada, a camera esta bloqueada)", (0, 0, 255)
        else:
            rosto, cor_rosto = "Rosto: encontrado", (0, 220, 0)
        for msg, cor in ((rosto, cor_rosto), (luz, cor_luz)):
            (tw, _), _ = cv2.getTextSize(msg, cv2.FONT_HERSHEY_SIMPLEX, 0.85, 2)
            cv2.putText(tela, msg, ((largura - tw) // 2, y), cv2.FONT_HERSHEY_SIMPLEX, 0.85, cor, 2, cv2.LINE_AA)
            y += 40

        bw, bh = 360, 90
        by = min(y + 15, altura - bh - 20)
        b_cal = (largura // 2 - bw - 20, by, largura // 2 - 20, by + bh)
        b_sair = (largura // 2 + 20, by, largura // 2 + 20 + bw, by + bh)
        _botao(tela, b_cal, "CALIBRAR", (40, 140, 40) if m is not None else (70, 70, 70))
        _botao(tela, b_sair, "SAIR", (40, 40, 160))
        cv2.imshow(JANELA, tela)

        k = cv2.waitKey(1) & 0xFF
        if k == 27 or _dentro(clique["pos"], b_sair):
            return False
        if _dentro(clique["pos"], b_cal) or k in (13, 32):
            if m is not None:
                return True
        clique["pos"] = None
        if automatico and visto_desde and agora - visto_desde > 1.0:
            return True


def _coletar(pontos, ler_medida, tela, largura, altura, bipe, cor):
    """Mostra cada ponto e junta as medidas do olho enquanto a pessoa olha para ele. None = cancelado."""
    altura_t, largura_t = tela.shape[:2]
    amostras, alvos = [], []
    for fx, fy in pontos:
        alvo = (int(fx * largura), int(fy * altura))
        inicio = time.time()
        bipe(900, 60)
        while True:
            t = time.time() - inicio
            if t > TEMPO_ACOMODAR + TEMPO_COLETA:
                break
            tela[:] = 20
            raio = int(40 - 28 * t / TEMPO_ACOMODAR) if t < TEMPO_ACOMODAR else 12
            cv2.circle(tela, alvo, raio, cor, -1, cv2.LINE_AA)
            cv2.circle(tela, alvo, 3, (255, 255, 255), -1, cv2.LINE_AA)
            m = ler_medida()
            if m is not None and t >= TEMPO_ACOMODAR:
                amostras.append(m.features)
                alvos.append(alvo)
            cv2.imshow(JANELA, tela)
            if cv2.waitKey(1) & 0xFF == 27:
                return None
    return amostras, alvos


# Pontos de conferencia: NAO entram no ajuste; servem para medir o erro de verdade
PONTOS_VALIDACAO = [(0.2, 0.5), (0.8, 0.5), (0.5, 0.2), (0.5, 0.8), (0.38, 0.62)]


def calibrar(ler_medida, obter_frame, largura, altura, bipe=lambda *_: None, automatico=False, quadros_media=5):
    """Retorna (MapaTela, ear_aberto), ("cancelado", None) ou (None, None) se falhou.

    ler_medida() -> Medida | None  (le um quadro da camera e mede os olhos)
    obter_frame() -> (frame, pontos do rosto ou None)
    """
    cv2.namedWindow(JANELA, cv2.WINDOW_NORMAL)
    cv2.moveWindow(JANELA, 0, 0)
    cv2.setWindowProperty(JANELA, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    tela = np.zeros((altura, largura, 3), np.uint8)

    if not tela_enquadramento(ler_medida, obter_frame, largura, altura, automatico):
        cv2.destroyWindow(JANELA)
        return "cancelado", None

    # Tela de aviso
    fim = time.time() + 4
    while time.time() < fim:
        tela[:] = 20
        _texto(tela, "CALIBRACAO", altura // 2 - 60, 1.6)
        _texto(tela, "Olhe fixo para cada ponto vermelho, sem piscar, ate ele sumir.", altura // 2 + 10)
        _texto(tela, f"Comeca em {int(fim - time.time()) + 1}...", altura // 2 + 70)
        ler_medida()  # mantem a camera rodando
        cv2.imshow(JANELA, tela)
        if cv2.waitKey(1) & 0xFF == 27:
            cv2.destroyWindow(JANELA)
            return "cancelado", None

    coleta = _coletar(PONTOS, ler_medida, tela, largura, altura, bipe, (40, 40, 230))
    if coleta is None:
        cv2.destroyWindow(JANELA)
        return "cancelado", None
    amostras, alvos = coleta
    brutas, alvos_brutos = list(amostras), list(alvos)

    if len(amostras) < 40:
        tela[:] = 20
        _texto(tela, "Nao consegui ver o rosto direito. Vou tentar de novo.", altura // 2)
        cv2.imshow(JANELA, tela)
        cv2.waitKey(2500)
        cv2.destroyWindow(JANELA)
        return None, None

    # Descarta amostras em que a pessoa piscou
    ears = np.array([a[2] for a in amostras])
    ear_aberto = float(np.median(ears))
    manter = ears > 0.75 * ear_aberto
    amostras = [a for a, k in zip(amostras, manter) if k]
    alvos = [a for a, k in zip(alvos, manter) if k]

    # Em cada ponto, descarta as amostras em que o olho "escapou" (longe da mediana daquele ponto)
    filtradas, alvos_f = [], []
    for alvo in set(alvos):
        grupo = np.array([a for a, b in zip(amostras, alvos) if b == alvo])
        if len(grupo) < 5:
            continue
        mediana = np.median(grupo, axis=0)
        escala = np.median(np.abs(grupo - mediana), axis=0) + 1e-6
        dist = np.max(np.abs(grupo[:, :2] - mediana[:2]) / escala[:2], axis=1)
        for a in grupo[dist < 3.0]:
            filtradas.append(a)
            alvos_f.append(alvo)
    if len(set(alvos_f)) >= 9:
        amostras, alvos = filtradas, alvos_f

    # Erro honesto: para cada ponto, ajusta sem ele e mede quanto erra nele
    erros = []
    for alvo in set(alvos):
        treino = [(a, b) for a, b in zip(amostras, alvos) if b != alvo]
        teste = [a for a, b in zip(amostras, alvos) if b == alvo]
        m = MapaTela()
        m.ajustar([a for a, _ in treino], [b for _, b in treino])
        px, py = np.median([m.prever(a) for a in teste], axis=0)
        erros.append(np.hypot(px - alvo[0], py - alvo[1]))
    mapa = MapaTela()
    mapa.ajustar(amostras, alvos)
    erro = float(np.median(erros))

    # Tremor real: com o olho parado num ponto, quanto o cursor (ja suavizado como no uso) varia?
    dists = []
    for alvo in set(alvos):
        grupo = [a for a, b in zip(amostras, alvos) if b == alvo]
        if len(grupo) < 8:
            continue
        suav = SuavizaFeatures(quadros_media)
        preds = np.array([mapa.prever(suav(a)) for a in grupo][4:])
        dists.extend(np.linalg.norm(preds - np.median(preds, axis=0), axis=1))
    mapa.ruido_px = float(np.percentile(dists, 90)) if dists else 100.0

    # Conferencia: 5 pontos novos (verdes) que nao entraram no ajuste -> erro e tremor de verdade
    tela[:] = 20
    _texto(tela, "Agora 5 pontos VERDES de conferencia. Mesma coisa: olhe fixo ate sumir.", altura // 2)
    cv2.imshow(JANELA, tela)
    cv2.waitKey(1800)
    valid = _coletar(PONTOS_VALIDACAO, ler_medida, tela, largura, altura, bipe, (40, 200, 40)) or ([], [])
    v_erros, v_tremor = [], []
    for alvo in set(valid[1]):
        grupo = [a for a, b in zip(*valid) if b == alvo and a[2] > 0.75 * ear_aberto]
        if len(grupo) < 8:
            continue
        suav = SuavizaFeatures(quadros_media)
        preds = np.array([mapa.prever(suav(a)) for a in grupo][4:])
        centro = np.median(preds, axis=0)
        v_erros.append(float(np.hypot(*(centro - np.array(alvo)))))
        v_tremor.extend(np.linalg.norm(preds - centro, axis=1))
    erro_valid = float(np.median(v_erros)) if v_erros else None
    tremor_valid = float(np.percentile(v_tremor, 90)) if v_tremor else None

    mapa.dados = {
        "amostras": brutas, "alvos": alvos_brutos,
        "validacao_amostras": valid[0], "validacao_alvos": valid[1],
        "ear_aberto": ear_aberto, "erro_loo_px": erro, "ruido_px": mapa.ruido_px,
        "erro_validacao_px": erro_valid if erro_valid is not None else -1,
        "tremor_validacao_px": tremor_valid if tremor_valid is not None else -1,
    }

    tela[:] = 20
    _texto(tela, "Calibracao pronta!", altura // 2 - 40, 1.4)
    _texto(tela, f"Erro: {int(erro)} px   |   tremor: {int(mapa.ruido_px)} px", altura // 2 + 20)
    if erro_valid is not None:
        _texto(tela, f"Conferencia (pontos verdes): erro {int(erro_valid)} px, tremor {int(tremor_valid)} px",
               altura // 2 + 70)
    cv2.imshow(JANELA, tela)
    bipe(1200, 150)
    cv2.waitKey(3500)
    cv2.destroyWindow(JANELA)
    print(f"[calibracao] {len(amostras)} amostras, erro ~{erro:.0f}px, tremor ~{mapa.ruido_px:.0f}px, "
          f"conferencia: erro {erro_valid} tremor {tremor_valid}, abertura do olho {ear_aberto:.3f}")
    return mapa, ear_aberto
