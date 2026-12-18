"""Gera os icones (olho e alvo) e cria os atalhos Rodar / Calibrar na Area de Trabalho."""
import os
import struct
import subprocess

import cv2
import numpy as np

PASTA = os.path.dirname(os.path.abspath(__file__))


def salvar_ico(img, caminho):
    ok, png = cv2.imencode(".png", img)
    dados = png.tobytes()
    cab = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(dados), 22)
    with open(caminho, "wb") as f:
        f.write(cab + dados)


def icone_olho(fundo):
    img = np.zeros((256, 256, 4), np.uint8)
    cv2.circle(img, (128, 128), 124, (*fundo, 255), -1, cv2.LINE_AA)
    cv2.ellipse(img, (128, 128), (95, 55), 0, 0, 360, (255, 255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (128, 128), 42, (60, 40, 20, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (128, 128), 20, (0, 0, 0, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (142, 114), 9, (255, 255, 255, 255), -1, cv2.LINE_AA)
    return img


def icone_alvo():
    img = icone_olho((30, 120, 230))
    for r in (110, 112):
        cv2.circle(img, (128, 128), r, (255, 255, 255, 255), 3, cv2.LINE_AA)
    for (x0, y0, x1, y1) in ((128, 0, 128, 40), (128, 216, 128, 256), (0, 128, 40, 128), (216, 128, 256, 128)):
        cv2.line(img, (x0, y0), (x1, y1), (255, 255, 255, 255), 8, cv2.LINE_AA)
    return img


salvar_ico(icone_olho((60, 160, 40)), os.path.join(PASTA, "rodar.ico"))
salvar_ico(icone_alvo(), os.path.join(PASTA, "calibrar.ico"))

ps = rf'''
$desk = [Environment]::GetFolderPath('Desktop')
Remove-Item "$desk\Controle pelo Olhar.lnk", "$desk\Olhar - Rodar.lnk", "$desk\Olhar - Calibrar.lnk" -ErrorAction SilentlyContinue
$w = New-Object -ComObject WScript.Shell
foreach ($a in @(@("Olhar", "", "rodar.ico"), @("Olhar - Refazer calibracao", "--calibrar", "calibrar.ico"))) {{
  $s = $w.CreateShortcut("$desk\$($a[0]).lnk")
  $s.TargetPath = "{PASTA}\iniciar.bat"
  $s.Arguments = $a[1]
  $s.WorkingDirectory = "{PASTA}"
  $s.WindowStyle = 7
  $s.IconLocation = "{PASTA}\$($a[2]),0"
  $s.Save()
  "$desk\$($a[0]).lnk"
}}
'''
print(subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout)
