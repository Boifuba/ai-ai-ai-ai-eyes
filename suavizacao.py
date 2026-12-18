"""Filtro One Euro: tira o tremor do cursor sem deixar ele lento nos movimentos grandes."""
import math


class _Passa_Baixa:
    def __init__(self):
        self.y = None

    def __call__(self, x, alfa):
        self.y = x if self.y is None else alfa * x + (1 - alfa) * self.y
        return self.y


class OneEuro:
    def __init__(self, min_cutoff=0.6, beta=0.004, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self._x, self._dx = _Passa_Baixa(), _Passa_Baixa()
        self._t = None
        self._ultimo = None

    @staticmethod
    def _alfa(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def reset(self):
        self._x, self._dx = _Passa_Baixa(), _Passa_Baixa()
        self._t = self._ultimo = None

    def __call__(self, x, t):
        if self._t is None:
            self._t, self._ultimo = t, x
            self._dx(0.0, 1.0)
            return self._x(x, 1.0)
        dt = max(t - self._t, 1e-3)
        self._t = t
        dx = (x - self._ultimo) / dt
        self._ultimo = x
        edx = self._dx(dx, self._alfa(self.d_cutoff, dt))
        cutoff = self.min_cutoff + self.beta * abs(edx)
        return self._x(x, self._alfa(cutoff, dt))
