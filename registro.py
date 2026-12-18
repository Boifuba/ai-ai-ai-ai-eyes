"""Coleta de dados para diagnostico: grava (so numeros, nenhuma imagem) tudo o que o programa ve e decide.

Cada vez que o programa abre, cria registros/sessao_AAAAMMDD_HHMMSS/ com:
  quadros.csv          uma linha por quadro da camera (rosto, olho, olhar, trava, cursor, stand-by...)
  eventos.txt          o que aconteceu e quando (piscadas, cliques, stand-by, calibracao...)
  calibracao.npz       amostras da calibracao e da validacao (para refazer as contas depois)
  config.json          copia das configuracoes usadas
"""
import json
import os
import shutil
import time

import numpy as np

COLUNAS = [
    "t", "fps", "rosto", "ear", "limite_fechado", "olho_fechado", "piscadas_pendentes",
    "pausado", "sem_olhos", "desvio_cabeca", "mouse_humano", "congelado", "em_sequencia",
    "olhar_x", "olhar_y", "trava_x", "trava_y", "cursor_x", "cursor_y", "raio", "salto", "ima",
    "f_h", "f_v", "f_ear", "f_nx", "f_ny", "f_yaw", "f_pitch",
]


class Registro:
    def __init__(self, pasta_base, arq_config):
        self.pasta = os.path.join(pasta_base, "registros", time.strftime("sessao_%Y%m%d_%H%M%S"))
        os.makedirs(self.pasta, exist_ok=True)
        try:
            shutil.copy(arq_config, os.path.join(self.pasta, "config.json"))
        except OSError:
            pass
        self._quadros = open(os.path.join(self.pasta, "quadros.csv"), "w", buffering=1, encoding="utf-8")
        self._quadros.write(",".join(COLUNAS) + "\n")
        self._eventos = open(os.path.join(self.pasta, "eventos.txt"), "w", buffering=1, encoding="utf-8")
        self.t0 = time.time()

    def evento(self, msg):
        linha = f"{time.time() - self.t0:8.2f}s  {msg}"
        print(linha)
        self._eventos.write(linha + "\n")

    def quadro(self, valores):
        def fmt(v):
            if v is None:
                return ""
            if isinstance(v, bool):
                return str(int(v))
            if isinstance(v, float):
                return f"{v:.4f}" if abs(v) < 10 else f"{v:.1f}"
            return str(v)
        self._quadros.write(",".join(fmt(valores.get(c)) for c in COLUNAS) + "\n")

    def calibracao(self, **arrays):
        np.savez(os.path.join(self.pasta, "calibracao.npz"), **{k: np.asarray(v) for k, v in arrays.items()})

    def info(self, nome, dados):
        with open(os.path.join(self.pasta, nome), "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=2, default=float)

    def fechar(self):
        self._quadros.close()
        self._eventos.close()
