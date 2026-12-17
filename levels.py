"""Fases do jogo. Cada fase descreve o mapa (salas e corredores) e alguns ajustes de dificuldade.

As salas usam as formas de map.py. O mapa tem 64x48 blocos; o Salão Oval (onde o jogador
começa e o chefe aparece) é uma elipse de 9x5 blocos de raio em volta de 'oval'.

- rooms: (nome, forma, centro, chão). forma = ('rect', w, h), ('ellipse', rx, ry),
  ('l', w, h, canto), ('cross', braço, espessura), ('diamond', r), ('t', w, espessura, haste),
  ('pillars', w, h) = retângulo com 4 colunas no meio
- links: pares de índices de salas ligadas por corredor; 'oval' liga ao Salão Oval
- timer: segundos até o alien aparecer
- enemy_speed: multiplicador da velocidade do alien
"""

LEVELS = [
    {
        'name': {'PT-BR': 'Casa Branca', 'EN-US': 'White House'},
        'oval': (32, 24),
        'rooms': [
            ('Biblioteca', ('rect', 10, 7), (8, 6), 'madeira'),
            ('Sala do Gabinete', ('l', 10, 7, 'se'), (22, 5), 'madeira_escura'),
            ('Sala de Situação', ('cross', 4, 3), (42, 7), 'metal'),
            ('Sala Leste', ('ellipse', 4, 4), (56, 7), 'madeira'),
            ('Sala de Imprensa', ('diamond', 5), (57, 24), 'madeira'),
            ('Salão de Jantar', ('pillars', 11, 7), (56, 40), 'madeira_escura'),
            ('Cozinha', ('t', 11, 3, 6), (42, 41), 'grade'),
            ('Sala Azul', ('ellipse', 5, 3), (22, 41), 'metal'),
            ('Sala Verde', ('l', 10, 7, 'nw'), (8, 40), 'madeira'),
            ('Rotunda', ('cross', 4, 3), (7, 24), 'grade'),
        ],
        # anel ligando todas as salas + 4 atalhos até o Salão Oval
        'links': [(i, (i + 1) % 10) for i in range(10)] + [(1, 'oval'), (4, 'oval'), (6, 'oval'), (9, 'oval')],
        'timer': 10,
        'enemy_speed': 1.0,
    },
    {
        'name': {'PT-BR': 'Ala Oeste', 'EN-US': 'West Wing'},
        'oval': (14, 24),
        'rooms': [
            ('Escritório do Vice', ('rect', 9, 6), (32, 6), 'madeira'),
            ('Sala Roosevelt', ('ellipse', 4, 3), (46, 6), 'madeira_escura'),
            ('Arquivo', ('pillars', 11, 7), (57, 8), 'metal'),
            ('Sala de Reuniões', ('rect', 9, 7), (32, 22), 'madeira_escura'),
            ('Gabinete de Crise', ('cross', 4, 3), (46, 22), 'metal'),
            ('Comunicações', ('diamond', 5), (57, 26), 'grade'),
            ('Refeitório', ('t', 11, 3, 6), (32, 40), 'grade'),
            ('Sala dos Assessores', ('l', 10, 7, 'ne'), (46, 40), 'madeira'),
            ('Barbearia', ('ellipse', 3, 3), (58, 41), 'madeira'),
            ('Portaria', ('rect', 8, 6), (10, 7), 'escuro'),
        ],
        # grade de salas à direita: caminhos mais longos e só duas saídas do Salão Oval
        'links': [(0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8),
                  (0, 3), (3, 6), (1, 4), (2, 5), (5, 8), (9, 0),
                  (9, 'oval'), (3, 'oval'), (6, 'oval')],
        'timer': 10,
        'enemy_speed': 1.0,
    },
    {
        'name': {'PT-BR': 'Bunker', 'EN-US': 'Bunker'},
        'oval': (32, 38),
        'rooms': [
            ('Depósito de Água', ('ellipse', 4, 3), (7, 6), 'metal'),
            ('Gerador', ('pillars', 11, 7), (20, 7), 'grade'),
            ('Centro de Comando', ('cross', 5, 3), (32, 8), 'metal'),
            ('Dormitório', ('rect', 10, 6), (45, 6), 'madeira_escura'),
            ('Arsenal', ('diamond', 4), (57, 7), 'grade'),
            ('Laboratório', ('l', 10, 7, 'sw'), (9, 22), 'metal'),
            ('Enfermaria', ('rect', 8, 6), (22, 22), 'madeira'),
            ('Sala de Rádio', ('ellipse', 4, 3), (42, 22), 'grade'),
            ('Túnel de Fuga', ('t', 11, 3, 6), (56, 22), 'escuro'),
            ('Cela', ('rect', 7, 5), (55, 40), 'metal'),
        ],
        # árvore sem anel: corredores sem saída, mais fácil de ficar encurralado
        'links': [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (2, 7), (4, 8),
                  (8, 9), (6, 'oval'), (7, 'oval')],
        'timer': 12,
        'enemy_speed': 1.05,
    },
]
