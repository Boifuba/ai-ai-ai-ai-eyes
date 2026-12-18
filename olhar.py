"""Extrai do rosto (MediaPipe Face Mesh) as medidas do olhar e da abertura dos olhos."""
import math
import numpy as np
import mediapipe as mp

# Indices dos pontos do Face Mesh (com refine_landmarks=True, 478 pontos)
# "dir" = olho direito da pessoa (lado esquerdo da imagem)
DIR_CANTO_EXT, DIR_CANTO_INT = 33, 133
DIR_IRIS = 468
DIR_EAR = (33, 160, 158, 133, 153, 144)
ESQ_CANTO_EXT, ESQ_CANTO_INT = 263, 362
ESQ_IRIS = 473
ESQ_EAR = (362, 385, 387, 263, 373, 380)
NARIZ = 1


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _ear(p, idx):
    """Eye Aspect Ratio: altura media do olho / largura. Cai perto de zero com o olho fechado."""
    p1, p2, p3, p4, p5, p6 = (p[i] for i in idx)
    return (_dist(p2, p6) + _dist(p3, p5)) / (2.0 * _dist(p1, p4) + 1e-9)


def _posicao_iris(p, canto_a, canto_b, iris):
    """Posicao da iris no sistema do olho: (horizontal, vertical), normalizada pela largura do olho."""
    a, b, c = np.array(p[canto_a]), np.array(p[canto_b]), np.array(p[iris])
    eixo = b - a
    largura = np.linalg.norm(eixo) + 1e-9
    u = eixo / largura
    n = np.array([-u[1], u[0]])
    rel = c - a
    return float(rel @ u / largura), float(rel @ n / largura)


class Medida:
    __slots__ = ("features", "ear")

    def __init__(self, features, ear):
        self.features = features  # vetor usado para estimar o ponto na tela
        self.ear = ear            # abertura media dos olhos


class RastreadorOlhar:
    def __init__(self):
        self._mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def medir(self, frame_rgb):
        h, w = frame_rgb.shape[:2]
        res = self._mesh.process(frame_rgb)
        if not res.multi_face_landmarks:
            return None, None
        lm = res.multi_face_landmarks[0].landmark
        p = [(q.x * w, q.y * h) for q in lm]

        ear_d = _ear(p, DIR_EAR)
        ear_e = _ear(p, ESQ_EAR)
        ear = (ear_d + ear_e) / 2.0

        # Horizontal: 0 = canto externo, 1 = canto interno. Espelha o olho esquerdo
        # para que os dois olhos andem no mesmo sentido quando a pessoa olha para o lado.
        hd, vd = _posicao_iris(p, DIR_CANTO_EXT, DIR_CANTO_INT, DIR_IRIS)
        he, ve = _posicao_iris(p, ESQ_CANTO_INT, ESQ_CANTO_EXT, ESQ_IRIS)
        h_olhar = (hd + he) / 2.0
        v_olhar = (vd + ve) / 2.0

        nariz = p[NARIZ]
        cantos = np.array([p[DIR_CANTO_EXT], p[DIR_CANTO_INT], p[ESQ_CANTO_INT], p[ESQ_CANTO_EXT]])
        meio_olhos = cantos.mean(axis=0)
        dist_olhos = _dist(p[DIR_CANTO_EXT], p[ESQ_CANTO_EXT]) + 1e-9
        # inclinacao aproximada da cabeca (girar para os lados / para cima e para baixo)
        yaw = (nariz[0] - meio_olhos[0]) / dist_olhos
        pitch = (nariz[1] - meio_olhos[1]) / dist_olhos
        features = np.array([
            h_olhar,
            v_olhar,
            ear,            # a palpebra desce quando a pessoa olha para baixo
            nariz[0] / w,   # compensa pequenos deslocamentos do corpo/cadeira
            nariz[1] / h,
            yaw,
            pitch,
        ])
        return Medida(features, ear), p


VERSAO_FEATURES = 3

# Escala minima de cada medida (h, v, abertura, posicao x/y do rosto, giro, inclinacao).
# Sem isso, uma medida que quase nao variou na calibracao (a cabeca, que ficou parada)
# vira um numero gigante no uso ao menor movimento, e o cursor dispara para as bordas.
ESCALA_MINIMA = np.array([0.01, 0.01, 0.01, 0.02, 0.02, 0.05, 0.05])
LIMITE_NORMALIZADO = 2.5
CABECA = slice(3, 7)


def _expandir(f):
    """Olhar em 2o grau + palpebra + giro da cabeca (linear). Testado com os dados reais gravados."""
    h, v, e, nx, ny, yaw, pitch = f
    return np.array([1.0, h, v, h * h, v * v, h * v, e, v * e, yaw, pitch])


class SuavizaFeatures:
    """Mediana dos ultimos quadros: tira o 'pulo' da iris quadro a quadro antes de virar posicao na tela."""

    def __init__(self, n=5):
        self.n = n
        self.buf = []

    def reset(self):
        self.buf = []

    def __call__(self, f):
        self.buf.append(f)
        if len(self.buf) > self.n:
            self.buf.pop(0)
        return np.median(np.array(self.buf), axis=0)


class MapaTela:
    """Regressao (ridge) das medidas do olho para coordenadas da tela, ajustada na calibracao."""

    def __init__(self, coef_x=None, coef_y=None, media=None, escala=None):
        self.coef_x, self.coef_y = coef_x, coef_y
        self.media, self.escala = media, escala

    @property
    def pronto(self):
        return self.coef_x is not None

    def _norm(self, f):
        n = (np.asarray(f) - self.media) / self.escala
        return np.clip(n, -LIMITE_NORMALIZADO, LIMITE_NORMALIZADO)

    def desvio_cabeca(self, f):
        """Quanto a cabeca saiu da posicao da calibracao (em unidades de escala; > ~3 = saiu)."""
        n = (np.asarray(f) - self.media) / self.escala
        return float(np.max(np.abs(n[CABECA])))

    def ajustar(self, amostras, alvos, ridge=0.5):
        F = np.array(amostras)
        self.media = F.mean(axis=0)
        self.escala = np.maximum(F.std(axis=0), ESCALA_MINIMA)
        X = np.array([_expandir(self._norm(f)) for f in F])
        T = np.array(alvos, dtype=float)
        A = X.T @ X + ridge * np.eye(X.shape[1])
        self.coef_x = np.linalg.solve(A, X.T @ T[:, 0])
        self.coef_y = np.linalg.solve(A, X.T @ T[:, 1])
        pred = X @ np.stack([self.coef_x, self.coef_y], axis=1)
        return float(np.mean(np.linalg.norm(pred - T, axis=1)))

    def prever(self, f):
        x = _expandir(self._norm(f))
        return float(x @ self.coef_x), float(x @ self.coef_y)

    def para_dict(self):
        return {k: getattr(self, k).tolist() for k in ("coef_x", "coef_y", "media", "escala")}

    @classmethod
    def de_dict(cls, d):
        return cls(*(np.array(d[k]) for k in ("coef_x", "coef_y", "media", "escala")))
