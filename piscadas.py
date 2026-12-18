"""Diferencia piscadas naturais (rapidas) de piscadas de proposito (olho fechado por mais tempo).

Regras (tempos ajustaveis no config.json):
  - Piscada natural (< piscada_minima_s): ignorada.
  - 1 piscada longa                     -> clique esquerdo
  - 2 piscadas longas seguidas          -> clique direito (ou duplo, ver config)
  - 3 piscadas longas seguidas          -> clique duplo
  - Olhos fechados ~2 s                 -> entra / sai do stand-by (na hora, com bipe)
  - recalibrar_fechando_olhos_s > 0     -> refaz a calibracao (desligado por padrao)
"""


class DetectorPiscadas:
    def __init__(self, cfg, ear_aberto):
        self.cfg = cfg
        self.limite_fechado = ear_aberto * cfg["olho_fechado_proporcao"]
        self.limite_aberto = ear_aberto * cfg["olho_aberto_proporcao"]
        self.fechado = False
        self.inicio_fechado = 0.0
        self.contagem = 0
        self.ultima = 0.0
        self.avisou_pausa = False
        self.avisou_recal = False

    def atualizar(self, ear, t):
        """Recebe a abertura do olho (ou None se o rosto sumiu) e devolve uma lista de eventos."""
        c = self.cfg
        ev = []
        if ear is not None:
            if not self.fechado and ear < self.limite_fechado:
                self.fechado = True
                self.inicio_fechado = t
                self.avisou_pausa = self.avisou_recal = False
                ev.append("fechou")
            elif self.fechado and ear > self.limite_aberto:
                self.fechado = False
                dur = t - self.inicio_fechado
                ev.append("abriu")
                recal = c.get("recalibrar_fechando_olhos_s", 0)
                if recal and dur >= recal:
                    self.contagem = 0
                    ev.append("recalibrar")
                elif dur >= c["pausar_fechando_olhos_s"]:
                    self.contagem = 0  # a pausa ja foi disparada enquanto o olho estava fechado
                elif c["piscada_minima_s"] <= dur <= c["piscada_maxima_s"]:
                    self.contagem += 1
                    self.ultima = t
                    ev.append("piscada_contada")
                # duracao entre maxima e pausa: cancelada de proposito

        # avisos sonoros enquanto o olho continua fechado, para a pessoa saber quando abrir
        if self.fechado:
            dur = t - self.inicio_fechado
            if not self.avisou_pausa and dur >= c["pausar_fechando_olhos_s"]:
                self.avisou_pausa = True
                self.contagem = 0
                ev.append("pausa")  # entra/sai do stand-by na hora, sem esperar abrir o olho
            recal = c.get("recalibrar_fechando_olhos_s", 0)
            if recal and not self.avisou_recal and dur >= recal:
                self.avisou_recal = True
                ev.append("aviso_recalibrar")

        # quando a janela entre piscadas acaba, decide qual clique foi
        if self.contagem and not self.fechado and t - self.ultima > c["janela_entre_piscadas_s"]:
            n, self.contagem = self.contagem, 0
            if n == 1:
                ev.append("clique_esquerdo")
            elif n == 2:
                ev.append("clique_duplo" if c["duas_piscadas"] == "duplo" else "clique_direito")
            else:
                ev.append("clique_duplo")
        return ev

    @property
    def em_sequencia(self):
        """True enquanto a pessoa esta no meio de uma sequencia de piscadas (cursor deve ficar parado)."""
        return self.fechado or self.contagem > 0
