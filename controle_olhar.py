"""Controle do mouse pelo olhar, com cliques por piscada.

Uso: python controle_olhar.py
Teclas na janelinha da camera (para o cuidador): C = recalibrar, P = pausar, Q ou ESC = sair.
"""
import json
import os
import sys
import threading
import time
import winsound
from collections import deque

# Sem isso o OpenCV trava ao abrir algumas webcams (ex.: ASUS HD) no Windows.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
import cv2
import numpy as np

import mouse
from calibracao import calibrar
from alvos import Ima
from fixacao import TravaFixacao
from grade import Grade
from olhar import VERSAO_FEATURES, MapaTela, RastreadorOlhar, SuavizaFeatures
from piscadas import DetectorPiscadas
from registro import Registro
from suavizacao import OneEuro

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQ_CONFIG = os.path.join(PASTA, "config.json")
ARQ_CALIB = os.path.join(PASTA, "calibracao.json")
JANELA_STATUS = "Controle pelo olhar"


def carregar_config():
    with open(ARQ_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def salvar_calibracao(mapa, ear_aberto, ruido_px, tela, amostras=None, alvos=None, uso=None):
    """Guarda a calibracao E as amostras brutas: assim ela sobrevive a qualquer mudanca no programa."""
    d = {"versao": VERSAO_FEATURES, "mapa": mapa.para_dict(), "ear_aberto": float(ear_aberto),
         "ruido_px": float(ruido_px), "tela": list(tela)}
    if amostras is not None:
        d["amostras"] = [list(map(float, a)) for a in amostras]
        d["alvos"] = [list(map(float, a)) for a in alvos]
    if uso:
        d["uso"] = [[list(map(float, f)), list(map(float, a))] for f, a in uso]
    with open(ARQ_CALIB, "w", encoding="utf-8") as f:
        json.dump(d, f)


class App:
    def __init__(self):
        self.cfg = carregar_config()
        self.largura, self.altura = mouse.tamanho_tela()
        self.cam = cv2.VideoCapture(self.cfg["camera"], cv2.CAP_MSMF)
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg["camera_largura"])
        self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg["camera_altura"])
        self.cam.set(cv2.CAP_PROP_FPS, 30)
        if not self.cam.isOpened():
            sys.exit("Nao consegui abrir a webcam. Veja se outro programa esta usando ela.")
        self.rastreador = RastreadorOlhar()
        self.ultimo_frame = None
        self.ultimo_pontos = None

        self.mapa = None
        self.detector = None
        self.pausado = False
        self.fx = OneEuro(self.cfg["suavizacao_min_cutoff"], self.cfg["suavizacao_beta"])
        self.fy = OneEuro(self.cfg["suavizacao_min_cutoff"], self.cfg["suavizacao_beta"])
        self.suaviza = SuavizaFeatures(self.cfg.get("quadros_media", 5))
        self.trava = TravaFixacao(self.cfg.get("fixacao_raio_px", 110), self.cfg.get("fixacao_quadros_para_sair", 3))
        self.id_fixacao = 0
        self.ima_pedido = None
        self.alvo_atual = None
        # Coleta de dados (so numeros, nenhuma imagem) para entender o que acontece no uso real
        self.registro = Registro(PASTA, ARQ_CONFIG) if self.cfg.get("registrar_olhar", True) else None
        self.q = {}               # valores do quadro atual, gravados no fim de cada volta do laco
        self.t_quadro_ant = None
        self.ima = Ima(self.cfg.get("ima_distancia_px", 70)) if self.cfg.get("ima_nos_botoes", True) else None
        self.cursor = (self.largura // 2, self.altura // 2)
        self.historico = deque(maxlen=60)  # (t, x, y) para voltar ao ponto antes da piscada
        self.congelado_em = None
        self.congelado_ate = 0.0
        self.sem_olhos = False       # stand-by automatico: rosto/olhos sumiram
        self.sem_rosto_desde = None
        self.humano_ate = 0.0        # stand-by enquanto alguem usa o mouse de verdade
        self.cabeca_fora = False     # stand-by: cabeca longe da posicao em que calibrou
        # modo "grade": mira por quadrados com zoom (o mouse nao segue o olho). modo "cursor": segue o olho.
        self.grade = Grade(self.largura, self.altura) if self.cfg.get("modo", "grade") == "grade" else None
        self.calib = None            # (amostras, alvos, ear, ruido) da ultima calibracao
        self.uso = []                # [(medidas do olho, centro do botao)] aprendidos nos cliques
        self.feat_hist = deque(maxlen=90)
        self.feat_antes = None
        self.alvo_antes = None

    # ---------- utilidades ----------
    def evento(self, *partes):
        msg = " ".join(str(p) for p in partes)
        if self.registro:
            self.registro.evento(msg)
        else:
            print(msg)

    def bipe(self, freq, ms):
        if self.cfg["sons"]:
            threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()

    def ler_medida(self):
        ok, frame = self.cam.read()
        if not ok:
            return None
        self.ultimo_frame = frame
        medida, self.ultimo_pontos = self.rastreador.medir(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        return medida

    def calibrar(self, automatico=False):
        while True:
            mapa, ear_aberto = calibrar(self.ler_medida, lambda: (self.ultimo_frame, self.ultimo_pontos),
                                        self.largura, self.altura, self.bipe, automatico,
                                        self.cfg.get("quadros_media", 5))
            if isinstance(mapa, MapaTela):
                break
            if self.mapa is not None:  # cancelado/falhou, mas ja existia uma calibracao
                return
            if mapa == "cancelado":
                sys.exit("Calibracao cancelada.")
        self.mapa = mapa
        self.detector = DetectorPiscadas(self.cfg, ear_aberto)
        self.fx.reset()
        self.fy.reset()
        self.suaviza.reset()
        self.trava.reset()
        self.ajustar_raio(mapa.ruido_px)
        if self.registro and getattr(mapa, "dados", None):
            dd = mapa.dados
            self.registro.calibracao(amostras=dd["amostras"], alvos=dd["alvos"],
                                     validacao_amostras=dd["validacao_amostras"],
                                     validacao_alvos=dd["validacao_alvos"])
            self.registro.info("calibracao_resumo.json", {k: v for k, v in dd.items()
                                                          if not isinstance(v, list)})
            self.evento(f"[calibracao] erro {dd['erro_loo_px']:.0f}px, tremor {dd['ruido_px']:.0f}px, "
                        f"conferencia erro {dd['erro_validacao_px']:.0f}px tremor {dd['tremor_validacao_px']:.0f}px, "
                        f"olho aberto {dd['ear_aberto']:.3f}")
        dados = getattr(mapa, "dados", None) or {}
        self.uso = []  # calibracao nova: comeca do zero
        if dados.get("amostras"):
            self.calib = (dados["amostras"], dados["alvos"], ear_aberto, mapa.ruido_px)
        salvar_calibracao(mapa, ear_aberto, mapa.ruido_px, (self.largura, self.altura),
                          dados.get("amostras"), dados.get("alvos"))

    def ajustar_raio(self, ruido_px):
        """O raio da trava acompanha o tremor medido: um pouco maior que ele, para o tremor nao 'escapar'."""
        minimo = self.cfg.get("fixacao_raio_px", 110)
        fator = self.cfg.get("fixacao_fator_tremor", 1.4)
        self.trava.raio = float(min(max(ruido_px * fator, minimo), self.cfg.get("fixacao_raio_max_px", 320)))
        self.evento(f"[trava] tremor medido {ruido_px:.0f}px -> raio da trava {self.trava.raio:.0f}px")

    def carregar_calibracao(self):
        if not os.path.exists(ARQ_CALIB):
            return False
        try:
            with open(ARQ_CALIB, encoding="utf-8") as f:
                d = json.load(f)
            mesma_tela = d.get("tela") == [self.largura, self.altura]
            if d.get("versao") == VERSAO_FEATURES and mesma_tela:
                self.mapa = MapaTela.de_dict(d["mapa"])
            elif d.get("amostras"):
                # O programa mudou (ou a tela): refaz as contas com as amostras salvas, sem pedir calibracao
                sx = self.largura / d["tela"][0]
                sy = self.altura / d["tela"][1]
                alvos = [(a[0] * sx, a[1] * sy) for a in d["alvos"]]
                self.mapa = MapaTela()
                self.mapa.ajustar(d["amostras"], alvos)
                salvar_calibracao(self.mapa, d["ear_aberto"], d.get("ruido_px", 100.0),
                                  (self.largura, self.altura), d["amostras"], alvos)
                self.evento("[inicio] calibracao recalculada a partir das amostras salvas")
            else:
                return False
            self.detector = DetectorPiscadas(self.cfg, d["ear_aberto"])
            if d.get("amostras"):
                self.calib = (d["amostras"], d["alvos"], d["ear_aberto"], d.get("ruido_px", 100.0))
                self.uso = [(f, a) for f, a in d.get("uso", [])]
                if self.uso:
                    self.reaprender()
            self.ajustar_raio(d.get("ruido_px", 100.0))
            self.evento("[inicio] calibracao anterior carregada")
            return True
        except Exception as e:
            self.evento("[inicio] calibracao salva invalida:", e)
            return False

    # ---------- aprender com o uso (sem precisar calibrar de novo) ----------
    def aprender(self, features, alvo):
        """Clique num botao = a pessoa estava olhando para ele. Vira amostra nova de calibracao."""
        if self.calib is None or not self.cfg.get("aprender_com_cliques", True):
            return
        self.uso.append((list(map(float, features)), [float(alvo[0]), float(alvo[1])]))
        self.uso = self.uso[-self.cfg.get("aprender_max_cliques", 40):]
        self.reaprender()
        amostras, alvos, ear, ruido = self.calib
        salvar_calibracao(self.mapa, ear, ruido, (self.largura, self.altura), amostras, alvos, self.uso)

    def reaprender(self):
        amostras, alvos, ear, ruido = self.calib
        peso = self.cfg.get("aprender_peso_clique", 15)  # cada clique vale por ~meio segundo de calibracao
        F = list(amostras) + [f for f, _ in self.uso for _ in range(peso)]
        T = list(alvos) + [a for _, a in self.uso for _ in range(peso)]
        novo = MapaTela()
        novo.ajustar(F, T)
        novo.ruido_px = ruido
        self.mapa = novo
        self.evento(f"[aprender] calibracao ajustada com {len(self.uso)} clique(s) do uso")

    def posicao_antes(self, segundos, t):
        """Onde o cursor estava 'segundos' atras (antes do olho comecar a fechar)."""
        for ti, x, y in reversed(self.historico):
            if t - ti >= segundos:
                return (x, y)
        return self.cursor

    # ---------- laco principal ----------
    def tratar_eventos_grade(self, ev, t):
        """Modo grade: o mouse nao segue o olho; as piscadas abrem, ampliam e clicam. True = evento tratado."""
        g = self.grade
        if ev == "pausa" and g.aberta:
            g.fechar()
            self.evento("[grade] cancelada")
            self.bipe(400, 200)
            return True
        if not ev.startswith("clique_") or self.em_standby(t):
            return ev == "fechou"  # cursor nao e congelado/movido no modo grade
        if not g.aberta:
            g.abrir()
            self.evento("[grade] aberta")
            self.bipe(900, 80)
            return True
        nivel = g.nivel
        pos = g.escolher()
        if pos is None:
            self.evento(f"[grade] ampliou (etapa {nivel} -> {g.nivel})")
            self.bipe(1000, 80)
            return True
        g.fechar()
        time.sleep(0.15)  # deixa a janela da grade sumir antes de clicar
        x, y = int(pos[0]), int(pos[1])
        {"clique_esquerdo": mouse.clique_esquerdo,
         "clique_direito": mouse.clique_direito,
         "clique_duplo": mouse.clique_duplo}[ev](x, y)
        self.cursor = (x, y)
        self.evento(f"[grade] {ev} em {x},{y}")
        self.bipe(1300, 120)
        return True

    def tratar_eventos(self, eventos, t):
        for ev in eventos:
            if self.grade is not None and self.tratar_eventos_grade(ev, t):
                continue
            if ev == "fechou" and self.congelado_em is None and not self.em_standby(t):
                self.congelado_em = self.posicao_antes(0.2, t)
                antes = [f for ti, f in self.feat_hist if t - 0.7 <= ti <= t - 0.15]
                self.feat_antes = np.median(np.array(antes), axis=0) if len(antes) >= 4 else None
                self.alvo_antes = self.alvo_atual
                mouse.mover(*self.congelado_em)
                self.cursor = self.congelado_em
            elif ev == "abriu":
                self.congelado_ate = t + 0.2  # olho ainda se acomodando
                self.suaviza.reset()          # descarta medidas de quando o olho estava fechando
                # (a trava de fixacao NAO e zerada: depois de piscar o cursor continua no mesmo alvo)
            elif ev == "piscada_contada":
                self.bipe(700, 40)
            elif ev == "aviso_recalibrar":
                self.bipe(1500, 250)
            elif ev == "pausa":
                self.pausado = not self.pausado
                self.evento("[stand-by]", "LIGADO" if self.pausado else "DESLIGADO (controlando o mouse)")
                self.bipe(400 if self.pausado else 1000, 300)
            elif ev == "recalibrar":
                self.calibrar(automatico=True)  # a pessoa nao consegue clicar: comeca sozinho
            elif not self.em_standby(t) and ev.startswith("clique_"):
                x, y = self.congelado_em or self.cursor
                {"clique_esquerdo": mouse.clique_esquerdo,
                 "clique_direito": mouse.clique_direito,
                 "clique_duplo": mouse.clique_duplo}[ev](x, y)
                self.evento(f"[{ev}] em {x},{y}")
                if self.alvo_antes is not None and self.feat_antes is not None:
                    r = self.alvo_antes
                    self.aprender(self.feat_antes, ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
                self.congelado_ate = t + 0.35

    def em_standby(self, t):
        """Stand-by = nao mexe nem clica o mouse."""
        return self.pausado or self.sem_olhos or self.cabeca_fora or t < self.humano_ate

    def verificar_mouse_de_verdade(self, t):
        """Se alguem mexer no mouse/touchpad, o programa solta o cursor por alguns segundos."""
        # O programa sempre sabe exatamente onde deixou o cursor; qualquer diferenca = pessoa mexendo.
        x, y = mouse.posicao()
        if abs(x - self.cursor[0]) > 2 or abs(y - self.cursor[1]) > 2:
            if t >= self.humano_ate:
                self.evento("[stand-by] mouse de verdade em uso")
            self.humano_ate = t + self.cfg.get("mouse_de_verdade_pausa_s", 4.0)
            self.cursor = (x, y)
            self.fx.reset()
            self.fy.reset()
            self.suaviza.reset()
            self.trava.reset()

    def verificar_olhos_visiveis(self, medida, t):
        """Sem rosto/olhos por um tempo -> stand-by automatico. Volta sozinho quando os olhos aparecem."""
        if medida is None:
            if self.sem_rosto_desde is None:
                self.sem_rosto_desde = t
            if not self.sem_olhos and t - self.sem_rosto_desde >= self.cfg.get("standby_sem_olhos_s", 1.0):
                self.sem_olhos = True
                self.evento("[stand-by] olhos nao encontrados")
                self.bipe(400, 200)
        else:
            self.sem_rosto_desde = None
            if self.sem_olhos:
                self.sem_olhos = False
                self.fx.reset()
                self.fy.reset()
                self.suaviza.reset()
                self.trava.reset()
                self.congelado_ate = t + 0.5
                self.evento("[stand-by] olhos de volta")
                self.bipe(1000, 120)

    def atualizar_cursor(self, medida, t):
        if self.grade is not None:
            return  # no modo grade o cursor nao segue o olho
        d = self.detector
        if self.em_standby(t) or d.em_sequencia or t < self.congelado_ate:
            return
        self.congelado_em = None
        px, py = self.q["olhar_x"], self.q["olhar_y"]

        # 1) trava de fixacao: o cursor fica no meio de onde o olho esta "tremendo"
        cx, cy, mudou = self.trava.atualizar(px, py)
        if mudou:
            self.id_fixacao += 1
            self.ima_pedido = None
        alvo_x, alvo_y = cx, cy

        # 2) ima: se a fixacao ja esta firme, puxa para o centro do botao/icone mais proximo
        if self.ima is not None:
            m = self.ima.distancia
            perto = lambda r: r and r[0] - m <= cx <= r[2] + m and r[1] - m <= cy <= r[3] + m
            if self.trava.firmeza >= 4:
                if self.ima_pedido != self.id_fixacao:
                    self.ima.pedir(cx, cy, self.id_fixacao)
                    self.ima_pedido = self.id_fixacao
                ret = self.ima.resultado(self.id_fixacao)
                if ret:
                    self.alvo_atual = ret
            # grudento: enquanto o olhar continuar perto do botao atual, o cursor nao sai dele
            if perto(self.alvo_atual):
                r = self.alvo_atual
                alvo_x, alvo_y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            else:
                self.alvo_atual = None

        self.q.update(trava_x=cx, trava_y=cy, salto=mudou, raio=self.trava.raio,
                      ima=self.alvo_atual is not None)

        if abs(alvo_x - self.cursor[0]) >= 3 or abs(alvo_y - self.cursor[1]) >= 3:
            self.cursor = (int(alvo_x), int(alvo_y))
            mouse.mover(*self.cursor)
        self.historico.append((t, *self.cursor))

    def mostrar_status(self, medida):
        if not self.cfg["mostrar_camera"] or self.ultimo_frame is None:
            return
        img = cv2.resize(cv2.flip(self.ultimo_frame, 1), (320, 180))
        t = time.time()
        if self.sem_olhos or medida is None:
            txt, cor = "STAND-BY: olhos nao encontrados", (0, 0, 255)
        elif self.pausado:
            txt, cor = "STAND-BY (feche olhos 2s p/ voltar)", (0, 200, 255)
        elif self.cabeca_fora:
            txt, cor = "STAND-BY: volte a cabeca p/ posicao", (0, 120, 255)
        elif t < self.humano_ate:
            txt, cor = "STAND-BY: mouse em uso", (0, 200, 255)
        elif self.detector.fechado:
            txt, cor = "olhos fechados...", (255, 200, 0)
        elif self.grade is not None:
            txt, cor = "ATIVO: pisque devagar p/ grade", (0, 220, 0)
        else:
            txt, cor = "ATIVO", (0, 220, 0)
        cv2.rectangle(img, (0, 0), (320, 26), (0, 0, 0), -1)
        cv2.putText(img, txt, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, cor, 1, cv2.LINE_AA)
        cv2.imshow(JANELA_STATUS, img)

    def rodar(self):
        # "Calibrar": sempre abre a tela da camera. "Rodar": usa a calibracao salva
        # e so abre a tela da camera se ainda nao houver uma.
        tem_calibracao = self.carregar_calibracao()
        if "--calibrar" in sys.argv or not tem_calibracao:
            self.calibrar()
        cv2.namedWindow(JANELA_STATUS, cv2.WINDOW_AUTOSIZE)
        cv2.moveWindow(JANELA_STATUS, self.largura - 340, self.altura - 260)
        cv2.setWindowProperty(JANELA_STATUS, cv2.WND_PROP_TOPMOST, 1)
        self.bipe(1000, 150)
        self.evento("[ativo] F12 fecha (de qualquer lugar), Pause liga/desliga stand-by. "
              "Na janelinha: Q/ESC sai, C recalibra, P stand-by")
        self.cursor = mouse.posicao()
        pause_antes = False

        while True:
            # Tecla de emergencia: funciona mesmo com outra janela em foco
            if mouse.tecla_apertada(mouse.F12):
                self.evento("[fim] F12 apertado")
                break
            pause_agora = mouse.tecla_apertada(mouse.PAUSE)
            t = time.time()
            if pause_agora and not pause_antes:
                self.tratar_eventos(["pausa"], t)
            pause_antes = pause_agora

            medida = self.ler_medida()
            t = time.time()
            if self.ultimo_frame is None:
                time.sleep(0.05)
                continue
            self.q = {"t": t - (self.registro.t0 if self.registro else 0), "rosto": medida is not None,
                      "fps": 1.0 / max(t - self.t_quadro_ant, 1e-3) if self.t_quadro_ant else None}
            self.t_quadro_ant = t
            if medida is not None:
                # onde o olhar esta, calculado SEMPRE (mesmo em stand-by), para os dados
                f = medida.features
                px, py = self.mapa.prever(self.suaviza(f))
                self.feat_hist.append((t, f))
                desvio = self.mapa.desvio_cabeca(f)
                fora = desvio > self.cfg.get("cabeca_limite", 3.0)
                if fora != self.cabeca_fora:
                    self.cabeca_fora = fora
                    self.evento("[stand-by] cabeca fora da posicao da calibracao" if fora else "[stand-by] cabeca de volta")
                    self.trava.reset()
                    self.suaviza.reset()
                self.q["desvio_cabeca"] = desvio
                self.q.update(ear=medida.ear, olhar_x=min(max(px, 0), self.largura - 1),
                              olhar_y=min(max(py, 0), self.altura - 1),
                              f_h=f[0], f_v=f[1], f_ear=f[2], f_nx=f[3], f_ny=f[4], f_yaw=f[5], f_pitch=f[6])
            self.verificar_olhos_visiveis(medida, t)
            self.verificar_mouse_de_verdade(t)
            eventos = self.detector.atualizar(medida.ear if medida else None, t)
            for ev in eventos:
                if ev not in ("fechou", "abriu"):
                    self.evento(f"[piscada] {ev}")
            self.tratar_eventos(eventos, t)
            if medida is not None:
                self.atualizar_cursor(medida, t)
            if self.grade is not None and self.grade.aberta:
                if self.em_standby(t):
                    self.grade.fechar()
                else:
                    self.grade.atualizar((self.q["olhar_x"], self.q["olhar_y"]) if medida is not None else None)
            self.mostrar_status(medida)
            if self.registro:
                d = self.detector
                self.q.update(limite_fechado=d.limite_fechado, olho_fechado=d.fechado,
                              piscadas_pendentes=d.contagem, pausado=self.pausado, sem_olhos=self.sem_olhos,
                              mouse_humano=t < self.humano_ate, congelado=t < self.congelado_ate,
                              em_sequencia=d.em_sequencia, cursor_x=self.cursor[0], cursor_y=self.cursor[1])
                self.registro.quadro(self.q)

            k = cv2.waitKey(1) & 0xFF
            if k in (27, ord("q")):
                break
            if k == ord("c"):
                self.calibrar()
            if k == ord("p"):
                self.tratar_eventos(["pausa"], t)

        self.cam.release()
        cv2.destroyAllWindows()
        if self.registro:
            self.evento("[fim] programa fechado")
            self.registro.fechar()


if __name__ == "__main__":
    import ctypes
    import traceback
    # So uma copia aberta por vez (duas copias brigariam pelo mouse e pela camera)
    _trava = ctypes.windll.kernel32.CreateMutexW(None, False, "ControlePeloOlhar_UmaCopia")
    if ctypes.windll.kernel32.GetLastError() == 183:
        sys.exit("O controle pelo olhar ja esta aberto.")
    app = App()
    try:
        app.rodar()
    except SystemExit:
        raise
    except Exception:
        app.evento("[ERRO] o programa caiu:\n" + traceback.format_exc())
        raise
