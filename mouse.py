"""Move e clica o mouse do Windows de verdade (funciona em qualquer programa)."""
import ctypes
import time

_user32 = ctypes.windll.user32

try:  # usa pixels reais mesmo com zoom de tela (125%, 150%...)
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    _user32.SetProcessDPIAware()

ESQ_DOWN, ESQ_UP = 0x0002, 0x0004
DIR_DOWN, DIR_UP = 0x0008, 0x0010


def tamanho_tela():
    return _user32.GetSystemMetrics(0), _user32.GetSystemMetrics(1)


class _Ponto(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def posicao():
    p = _Ponto()
    _user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


F12, PAUSE = 0x7B, 0x13


def tecla_apertada(vk):
    """Funciona mesmo com outra janela em foco (tecla de emergencia)."""
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


def mover(x, y):
    _user32.SetCursorPos(int(x), int(y))


def _clique(down, up):
    _user32.mouse_event(down, 0, 0, 0, 0)
    time.sleep(0.03)
    _user32.mouse_event(up, 0, 0, 0, 0)


def clique_esquerdo(x, y):
    mover(x, y)
    _clique(ESQ_DOWN, ESQ_UP)


def clique_direito(x, y):
    mover(x, y)
    _clique(DIR_DOWN, DIR_UP)


def clique_duplo(x, y):
    mover(x, y)
    _clique(ESQ_DOWN, ESQ_UP)
    time.sleep(0.06)
    _clique(ESQ_DOWN, ESQ_UP)
