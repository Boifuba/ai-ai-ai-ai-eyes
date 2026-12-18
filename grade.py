"""Grade com zoom: mirar sem precisar de precisao.

A webcam erra o olhar em ~3 cm, entao nao da para mirar direto num icone. Em vez disso:
  1. A tela vira 9 quadrados grandes. O quadrado para onde a pessoa olha ACENDE
     (e um ponto mostra onde o programa acha que ela esta olhando -> da para conferir se acerta).
  2. Piscada longa: aquele quadrado e ampliado na tela inteira, de novo com 9 quadrados.
  3. Na ultima etapa a piscada clica no centro do quadrado aceso
     (1 piscada = clique esquerdo, 2 = direito, 3 = duplo).
Fechar os olhos ~2 s cancela.
"""
from collections import Counter, deque

import cv2
import numpy as np
from PIL import ImageGrab

JANELA = "Grade"


class Grade:
    def __init__(self, largura, altura, divisoes=3, niveis=3, quadros_estaveis=10):
        self.L, self.A = largura, altura
        self.n = divisoes
        self.niveis = niveis
        self.historico = deque(maxlen=quadros_estaveis)  # quadrado tem que ficar aceso um tempinho
        self.aberta = False
        self.celula = None

    # ---------- abrir / fechar ----------
    def abrir(self):
        img = np.array(ImageGrab.grab(bbox=(0, 0, self.L, self.A)))[:, :, ::-1].copy()  # RGB -> BGR
        self.tela_original = img
        self.regiao = (0.0, 0.0, float(self.L), float(self.A))   # parte da tela real que esta sendo mostrada
        self.nivel = 1
        self.historico.clear()
        self.celula = None
        cv2.namedWindow(JANELA, cv2.WINDOW_NORMAL)
        cv2.moveWindow(JANELA, 0, 0)
        cv2.setWindowProperty(JANELA, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.setWindowProperty(JANELA, cv2.WND_PROP_TOPMOST, 1)
        self.aberta = True

    def fechar(self):
        if self.aberta:
            cv2.destroyWindow(JANELA)
            cv2.waitKey(1)
        self.aberta = False

    # ---------- a cada quadro ----------
    def atualizar(self, olhar):
        """olhar = (x, y) na tela, ou None. Desenha a grade com o quadrado aceso."""
        if not self.aberta:
            return
        if olhar is not None:
            cx = int(np.clip(olhar[0] / self.L * self.n, 0, self.n - 1))
            cy = int(np.clip(olhar[1] / self.A * self.n, 0, self.n - 1))
            self.historico.append((cx, cy))
            # o quadrado aceso so troca quando a maioria dos ultimos quadros concorda (nao fica piscando)
            mais, votos = Counter(self.historico).most_common(1)[0]
            if self.celula is None or votos > len(self.historico) * 0.6:
                self.celula = mais
        self._desenhar(olhar)

    def _desenhar(self, olhar):
        x0, y0, x1, y1 = self.regiao
        recorte = self.tela_original[int(y0):int(y1), int(x0):int(x1)]
        img = cv2.resize(recorte, (self.L, self.A), interpolation=cv2.INTER_LINEAR if self.nivel > 1 else cv2.INTER_AREA)
        img = (img * 0.55).astype(np.uint8)  # escurece para a grade aparecer
        cw, ch = self.L / self.n, self.A / self.n
        if self.celula is not None:
            i, j = self.celula
            a, b = int(i * cw), int(j * ch)
            c, d = int((i + 1) * cw), int((j + 1) * ch)
            img[b:d, a:c] = cv2.resize(recorte, (self.L, self.A))[b:d, a:c]  # quadrado aceso fica claro
            cv2.rectangle(img, (a + 3, b + 3), (c - 3, d - 3), (0, 220, 255), 8)
        for k in range(1, self.n):
            cv2.line(img, (int(k * cw), 0), (int(k * cw), self.A), (255, 255, 255), 2)
            cv2.line(img, (0, int(k * ch)), (self.L, int(k * ch)), (255, 255, 255), 2)
        if olhar is not None:
            cv2.circle(img, (int(olhar[0]), int(olhar[1])), 14, (0, 0, 255), 3, cv2.LINE_AA)
        dica = (f"Etapa {self.nivel} de {self.niveis}: olhe para o quadrado e pisque devagar para "
                + ("CLICAR (1 = esquerdo, 2 = direito)" if self.nivel == self.niveis else "AMPLIAR")
                + ".  Olhos fechados 2 s = cancelar.")
        cv2.rectangle(img, (0, 0), (self.L, 44), (0, 0, 0), -1)
        cv2.putText(img, dica, (16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow(JANELA, img)

    # ---------- piscada ----------
    def escolher(self):
        """Piscada confirmada. Devolve None (ampliou) ou (x, y) na tela real para clicar."""
        if self.celula is None:
            return None
        i, j = self.celula
        x0, y0, x1, y1 = self.regiao
        w, h = (x1 - x0) / self.n, (y1 - y0) / self.n
        nova = (x0 + i * w, y0 + j * h, x0 + (i + 1) * w, y0 + (j + 1) * h)
        if self.nivel >= self.niveis:
            return ((nova[0] + nova[2]) / 2, (nova[1] + nova[3]) / 2)
        self.regiao = nova
        self.nivel += 1
        self.historico.clear()
        self.celula = None
        return None
