"""Ima nos botoes: puxa o cursor para o centro do botao/icone/link mais proximo do olhar.

Usa a acessibilidade do Windows (UI Automation) para saber onde ficam os elementos
clicaveis de qualquer programa. A busca roda em segundo plano para nao travar a camera.
"""
import math
import os
import threading

import uiautomation as uia

CLICAVEIS = {
    "ButtonControl", "HyperlinkControl", "ListItemControl", "MenuItemControl", "TabItemControl",
    "CheckBoxControl", "RadioButtonControl", "TreeItemControl", "SplitButtonControl",
    "ComboBoxControl", "DataItemControl", "ImageControl",
}
MAIOR_ALVO = (500, 220)   # elementos maiores que isso (janelas, paineis) nao contam como alvo
MEU_PID = os.getpid()


def _clicavel(ctrl):
    """Sobe a partir do elemento sob o ponto ate achar algo clicavel e pequeno."""
    for _ in range(6):
        if ctrl is None:
            return None
        try:
            if ctrl.ProcessId == MEU_PID:
                return None
            r = ctrl.BoundingRectangle
            w, h = r.right - r.left, r.bottom - r.top
            if ctrl.ControlTypeName in CLICAVEIS and 0 < w <= MAIOR_ALVO[0] and 0 < h <= MAIOR_ALVO[1]:
                return (r.left, r.top, r.right, r.bottom)
            ctrl = ctrl.GetParentControl()
        except Exception:
            return None
    return None


def procurar(x, y, distancia):
    """Retorna o retangulo do alvo clicavel mais proximo de (x, y), ou None."""
    pontos = [(x, y)] + [
        (x + distancia * math.cos(a), y + distancia * math.sin(a))
        for a in [i * math.pi / 4 for i in range(8)]
    ]
    melhor, melhor_d = None, None
    vistos = set()
    for px, py in pontos:
        try:
            ret = _clicavel(uia.ControlFromPoint(int(px), int(py)))
        except Exception:
            ret = None
        if ret is None or ret in vistos:
            continue
        vistos.add(ret)
        cx, cy = (ret[0] + ret[2]) / 2, (ret[1] + ret[3]) / 2
        # distancia do olhar ate a borda do alvo (0 se o olhar ja esta dentro dele)
        dx = max(ret[0] - x, 0, x - ret[2])
        dy = max(ret[1] - y, 0, y - ret[3])
        d = math.hypot(dx, dy)
        if d <= distancia and (melhor_d is None or d < melhor_d):
            melhor, melhor_d = ret, d
    return melhor


class Ima:
    """Faz a busca em uma thread; o laco principal so le o ultimo resultado."""

    def __init__(self, distancia_px=70):
        self.distancia = distancia_px
        self._pedido = None
        self._resultado = None   # (pedido, retangulo ou None)
        self._evento = threading.Event()
        threading.Thread(target=self._trabalhar, daemon=True).start()

    def pedir(self, x, y, id_fixacao):
        self._pedido = (x, y, id_fixacao)
        self._evento.set()

    def resultado(self, id_fixacao):
        r = self._resultado
        if r and r[0] == id_fixacao:
            return r[1]
        return None

    def _trabalhar(self):
        with uia.UIAutomationInitializerInThread():
            while True:
                self._evento.wait()
                self._evento.clear()
                x, y, ident = self._pedido
                try:
                    ret = procurar(x, y, self.distancia)
                except Exception:
                    ret = None
                self._resultado = (ident, ret)
