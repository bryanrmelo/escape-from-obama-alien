"""Sprite do alien desenhado em código (pixel art 14x16, ampliado 2x = 28x32).

Cada letra da grade é uma cor; '.' é transparente. Frames: andando (2 por direção) e atacando.
"""
import pygame

SCALE = 2
COLORS = {
    'G': (110, 220, 90),   # pele
    'g': (60, 150, 55),    # sombra da pele
    'K': (12, 12, 24),     # olho
    'w': (235, 255, 235),  # brilho do olho
    'B': (45, 60, 75),     # roupa
    'b': (30, 40, 52),     # sombra da roupa
    'M': (150, 20, 40),    # boca aberta
    'C': (230, 240, 200),  # garras
}

HEAD_FRONT = [
    '....GGGGGG....',
    '..GGGGGGGGGG..',
    '.GGGGGGGGGGGG.',
    '.GGGGGGGGGGGG.',
    'GGKKKGGGGKKKGG',
    'GwKKKKGGKKKKwG',
    'GGGKKKGGKKKGGG',
    '.gGGGGGGGGGGg.',
    '..gGGGGGGGGg..',
    '...ggGGGGgg...',
]
HEAD_BACK = [
    '....GGGGGG....',
    '..GGGGGGGGGG..',
    '.GGGGGGGGGGGG.',
    '.GGGGGGGGGGGG.',
    'GGGGGGGGGGGGGG',
    'GGGGGGGGGGGGGG',
    'gGGGGGGGGGGGGg',
    '.gGGGGGGGGGGg.',
    '..gggGGGGggg..',
    '...ggggggggg..',
]
HEAD_SIDE = [  # olhando para a direita
    '....GGGGGG....',
    '..GGGGGGGGGG..',
    '.GGGGGGGGGGGG.',
    '.GGGGGGGGGGGG.',
    'GGGGGGGGKKKKGG',
    'GGGGGGGKKKKKwG',
    'gGGGGGGGKKKGGG',
    '.gGGGGGGGGGGG.',
    '..gGGGGGGGGG..',
    '...ggGGGGGg...',
]
BODY_A = [
    '.....gGGg.....',
    '...BBBBBBBB...',
    '..GBBBBBBBBG..',
    '..GbBBBBBBbG..',
    '....BB..BB....',
    '....GG...GG...',
]
BODY_B = [
    '.....gGGg.....',
    '...BBBBBBBB...',
    '..GBBBBBBBBG..',
    '..GbBBBBBBbG..',
    '....BB..BB....',
    '...GG...GG....',
]
# ataque: boca aberta, braços erguidos com garras
HEAD_ATTACK = [
    '....GGGGGG....',
    '..GGGGGGGGGG..',
    '.GGGGGGGGGGGG.',
    '.GKKGGGGGGKKG.',
    'GGKKKKGGKKKKGG',
    'GwKKKKGGKKKKwG',
    'GGGKKGGGGKKGGG',
    '.gGGGMMMMGGGg.',
    '..gGGMMMMGGg..',
    '...ggGGGGgg...',
]
BODY_ATTACK = [
    'C....gGGg....C',
    'GG.BBBBBBBB.GG',
    '.GGBBBBBBBBGG.',
    '...bBBBBBBb...',
    '....BB..BB....',
    '...GG....GG...',
]


def build(rows):
    surf = pygame.Surface((len(rows[0]) * SCALE, len(rows) * SCALE), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in COLORS:
                surf.fill(COLORS[ch], (x * SCALE, y * SCALE, SCALE, SCALE))
    return surf


def make_frames():
    """Devolve {direção: [frame1, frame2]} e o frame de ataque.
    Direções seguem as imagens antigas: 1 direita, 2 esquerda, 3 baixo, 4 cima."""
    right = [build(HEAD_SIDE + BODY_A), build(HEAD_SIDE + BODY_B)]
    frames = {
        1: right,
        2: [pygame.transform.flip(f, True, False) for f in right],
        3: [build(HEAD_FRONT + BODY_A), build(HEAD_FRONT + BODY_B)],
        4: [build(HEAD_BACK + BODY_A), build(HEAD_BACK + BODY_B)],
    }
    return frames, build(HEAD_ATTACK + BODY_ATTACK)
