import pygame

WALK_SPEED = 3
RUN_SPEED = 6


class Character:

    def __init__(self):
        # carrega as 4 direções uma vez só (antes era carregado do disco a cada quadro)
        self.images = {n: pygame.image.load(f'images/character/{n}.png').convert_alpha() for n in (1, 2, 3, 4)}
        self.image = self.images[3]
        self.rect = self.image.get_rect()
        self.velocity = WALK_SPEED
        self.move_right = False
        self.move_left = False
        self.move_down = False
        self.move_up = False

    def stop(self):
        self.move_right = self.move_left = self.move_up = self.move_down = False

    def update(self, game_map):
        dx = (self.move_right - self.move_left) * self.velocity
        dy = (self.move_down - self.move_up) * self.velocity
        if dx > 0:
            self.image = self.images[1]
        elif dx < 0:
            self.image = self.images[2]
        if dy > 0:
            self.image = self.images[3]
        elif dy < 0:
            self.image = self.images[4]

        # move um eixo de cada vez para conseguir deslizar encostado na parede
        self.rect.x += dx
        if game_map.blocked(self.rect):
            self.rect.x -= dx
        self.rect.y += dy
        if game_map.blocked(self.rect):
            self.rect.y -= dy
