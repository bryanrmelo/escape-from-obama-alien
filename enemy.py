import pygame
from map import TILE

REPATH_TIME = 0.25  # de quanto em quanto tempo (s) recalcula o caminho, mesmo sem o jogador mudar de bloco


class Enemy:
    def __init__(self):
        self.images = {n: pygame.image.load(f'images/enemy/{n}.png').convert_alpha() for n in (1, 2, 3, 4)}
        self.image = self.images[3]
        self.rect = self.image.get_rect()
        self.velocity = 2.4  # pixels por quadro; o jogador anda 3, então dá para fugir andando
        self.pos = pygame.Vector2(self.rect.center)  # posição com casas decimais (o rect só guarda inteiros)
        self.path = []  # lista de blocos (x, y) até o jogador
        self.target_cell = None  # bloco do jogador quando o caminho foi calculado
        self.repath_timer = 0

    def place(self, center):
        self.rect.center = center
        self.pos = pygame.Vector2(center)
        self.path = []

    def update(self, character, game_map, dt):
        player_cell = game_map.to_cell(character.rect.center)

        # recalcula o caminho quando o jogador muda de bloco ou a cada REPATH_TIME
        self.repath_timer -= dt
        if player_cell != self.target_cell or self.repath_timer <= 0:
            self.path = game_map.find_path(game_map.to_cell(self.pos), player_cell)
            self.target_cell = player_cell
            self.repath_timer = REPATH_TIME
            self.skip_cell_behind()

        # próximo ponto: centro do próximo bloco do caminho, ou o próprio jogador no último bloco
        if len(self.path) > 1:
            target = pygame.Vector2(game_map.to_pixels(self.path[0]))
        else:
            target = pygame.Vector2(character.rect.center)

        self.move_towards(target)
        # chegou no centro do bloco? passa para o próximo
        if len(self.path) > 1 and self.pos.distance_to(target) < 0.5:
            self.path.pop(0)

    def skip_cell_behind(self):
        # o caminho começa no bloco atual do inimigo. Se ele já saiu do centro desse bloco
        # em direção ao segundo, pula o primeiro para não dar uma "ré" antes de seguir.
        if len(self.path) < 2:
            return
        (x0, y0), (x1, y1) = self.path[0], self.path[1]
        c0 = pygame.Vector2(x0 * TILE + TILE // 2, y0 * TILE + TILE // 2)
        c1 = pygame.Vector2(x1 * TILE + TILE // 2, y1 * TILE + TILE // 2)
        # está no segmento entre os dois centros?
        if (c1 - c0).dot(self.pos - c0) > 0 and (self.pos.x == c0.x or self.pos.y == c0.y):
            self.path.pop(0)

    def move_towards(self, target):
        delta = target - self.pos
        if delta.length() == 0:
            return
        step = delta if delta.length() <= self.velocity else delta.normalize() * self.velocity
        self.pos += step
        self.rect.center = (round(self.pos.x), round(self.pos.y))

        # escolhe a imagem pela direção principal do movimento
        if abs(step.x) >= abs(step.y):
            self.image = self.images[1] if step.x > 0 else self.images[2]
        else:
            self.image = self.images[3] if step.y > 0 else self.images[4]
