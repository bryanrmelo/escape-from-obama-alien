import math
import pygame

BASE_SPEED = 2.4  # referência das velocidades do jogador (pixels por quadro)
WALK_SPEED = BASE_SPEED * 0.9  # 2,16: andando o alien te alcança
RUN_SPEED = BASE_SPEED * 1.15  # 2,76: correndo é só um pouco mais rápido que o alien perseguindo

STAMINA_MAX = 1.0
STAMINA_DRAIN = 0.3  # por segundo correndo (dura ~3,3 s)
STAMINA_REGEN = 0.2  # por segundo sem correr
STAMINA_MIN_TO_RUN = 0.25  # depois de esgotar, só volta a correr com 25%


class Character:

    def __init__(self):
        # carrega as 4 direções uma vez só (antes era carregado do disco a cada quadro)
        self.images = {n: pygame.image.load(f'images/character/{n}.png').convert_alpha() for n in (1, 2, 3, 4)}
        self.image = self.images[3]
        self.rect = self.image.get_rect()
        self.velocity = WALK_SPEED
        self.wants_run = False  # Shift apertado
        self.stamina = STAMINA_MAX
        self.exhausted = False  # esgotou: precisa recuperar um pouco antes de correr de novo
        self.rem_x = self.rem_y = 0.0  # sobra de frações de pixel entre quadros
        self.move_right = False
        self.move_left = False
        self.move_down = False
        self.move_up = False
        self.moving = False
        self.walk_time = 0
        self.bob = 0  # pulinho do passo, em pixels

    def stop(self):
        self.move_right = self.move_left = self.move_up = self.move_down = False
        self.wants_run = False

    def reset_stamina(self):
        self.stamina = STAMINA_MAX
        self.exhausted = False

    def update_stamina(self, dt):
        running = self.wants_run and self.moving and not self.exhausted
        if running:
            self.stamina = max(0.0, self.stamina - STAMINA_DRAIN * dt)
            if self.stamina == 0:
                self.exhausted = True
        else:
            self.stamina = min(STAMINA_MAX, self.stamina + STAMINA_REGEN * dt)
            if self.exhausted and self.stamina >= STAMINA_MIN_TO_RUN:
                self.exhausted = False
        self.velocity = RUN_SPEED if running else WALK_SPEED

    def running(self):
        return self.velocity == RUN_SPEED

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
        self.moving = bool(dx or dy)

        # a velocidade tem casas decimais e o rect só aceita inteiros: acumula a sobra
        self.rem_x += dx
        step_x = int(self.rem_x)
        self.rem_x -= step_x
        self.rect.x += step_x
        if game_map.blocked(self.rect):
            self.rect.x -= step_x
        self.rem_y += dy
        step_y = int(self.rem_y)
        self.rem_y -= step_y
        self.rect.y += step_y
        if game_map.blocked(self.rect):
            self.rect.y -= step_y

    def animate(self, dt):
        # balança para cima e para baixo enquanto anda, mais rápido correndo
        if self.moving:
            self.walk_time += dt * self.velocity * 4
            self.bob = round(abs(math.sin(self.walk_time)) * 2)
        else:
            self.walk_time = 0
            self.bob = 0
