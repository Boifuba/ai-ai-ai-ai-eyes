"""Trava de fixacao: segura o cursor parado no MEIO de onde a pessoa esta olhando.

O olho humano nunca fica 100% parado (micro-movimentos) e a webcam ainda soma ruido.
Em vez de seguir cada pulinho, o programa trata o olhar como "fixacoes" e "saltos":

  - Enquanto os pontos estimados ficam dentro de um raio, e a MESMA fixacao:
    o cursor fica no centro (mediana) de todos esses pontos, que vai ficando mais
    exato quanto mais tempo a pessoa olha.
  - So quando varios quadros seguidos caem longe do centro e considerado um salto
    do olho para outro lugar, e ai comeca uma fixacao nova la.

E a mesma ideia do "lock-on radius / fixation radius" do OptiKey e da deteccao de
fixacao por dispersao (I-DT) usada em pesquisa de eye tracking.
"""
import numpy as np


class TravaFixacao:
    def __init__(self, raio_px=110, quadros_para_sair=4, memoria=40, folga_saida=1.3):
        self.raio = raio_px
        self.folga_saida = folga_saida  # para sair precisa ir ALEM do raio (evita ficar trocando na borda)
        self.quadros_para_sair = quadros_para_sair
        self.memoria = memoria       # quantos pontos lembra (~2 s): deixa o centro se ajustar devagar
        self.pontos = []
        self.fora = []
        self.centro = None
        self.saida = None

    def reset(self):
        self.pontos, self.fora, self.centro, self.saida = [], [], None, None

    @property
    def firmeza(self):
        """Quantos quadros a fixacao atual ja tem (quanto mais, mais confiavel o centro)."""
        return len(self.pontos)

    def atualizar(self, x, y):
        """Recebe o ponto bruto estimado; devolve (cx, cy, mudou_de_lugar)."""
        p = np.array([x, y], float)
        if self.centro is None:
            self.pontos = [p]
            self.centro = self.saida = p
            return float(p[0]), float(p[1]), True

        d = np.linalg.norm(p - self.centro)
        if d <= self.raio:
            self.pontos.append(p)
            self.pontos = self.pontos[-self.memoria:]
            self.fora = []
            mudou = False
        elif d <= self.raio * self.folga_saida:
            # zona de folga: nao conta para o centro, mas tambem nao conta como salto
            return float(self.saida[0]), float(self.saida[1]), False
        else:
            self.fora.append(p)
            if len(self.fora) < self.quadros_para_sair:
                return float(self.saida[0]), float(self.saida[1]), False
            # varios quadros seguidos longe: confere se eles concordam entre si (salto real)
            fora = np.array(self.fora)
            novo_centro = np.median(fora, axis=0)
            if np.linalg.norm(novo_centro - self.centro) <= self.raio * self.folga_saida:
                self.fora = self.fora[1:]  # na media, ainda e o mesmo lugar: foi so tremor grande
                return float(self.saida[0]), float(self.saida[1]), False
            if np.max(np.linalg.norm(fora - novo_centro, axis=1)) > self.raio:
                self.fora = self.fora[1:]  # ainda esta se mexendo; espera assentar
                return float(self.saida[0]), float(self.saida[1]), False
            self.pontos, self.fora = list(fora), []
            mudou = True

        self.centro = np.median(np.array(self.pontos), axis=0)
        # O que aparece na tela so anda se o centro mudou de verdade (nao fica "arrastando" pixel a pixel)
        limite = max(10.0, self.raio * 0.15)
        if mudou or self.saida is None or np.linalg.norm(self.centro - self.saida) > limite:
            self.saida = self.centro.copy()
        return float(self.saida[0]), float(self.saida[1]), mudou
