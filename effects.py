import random
import pygame


class Effects:
    """Partículas, tremor de tela, clarão e itens voando para o HUD."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.particles = []  # [x, y, vx, vy, vida, vida_total, cor] em coordenadas do mapa
        self.flying = []  # [imagem, início, fim, progresso]
        self.shake_time = 0
        self.shake_strength = 0
        self.flash_color = None
        self.flash_time = 0
        self.flash_total = 1
        self.text_start = 0

    # ---------- disparar efeitos ----------

    def burst(self, pos, color, count):
        # explosão de partículas saindo em todas as direções
        for _ in range(count):
            vx, vy = random.uniform(-90, 90), random.uniform(-120, 40)
            life = random.uniform(0.4, 0.9)
            self.particles.append([pos[0], pos[1], vx, vy, life, life, color])

    def sparkle(self, pos, chance):
        # brilhinho subindo do item de vez em quando
        if random.random() < chance / 2000:
            x = pos[0] + random.uniform(-8, 8)
            self.particles.append([x, pos[1], 0, -25, 0.7, 0.7, (255, 240, 150)])

    def fly(self, image, start, end):
        self.flying.append([image, pygame.Vector2(start), pygame.Vector2(end), 0.0])

    def shake(self, duration, strength):
        self.shake_time = duration
        self.shake_strength = strength

    def flash(self, color, duration):
        self.flash_color = color
        self.flash_time = self.flash_total = duration

    # ---------- atualizar ----------

    def update(self, dt):
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 200 * dt if p[2] else 0  # gravidade só nas partículas de explosão
            p[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        for f in self.flying:
            f[3] += dt * 2  # leva meio segundo até o HUD
        self.flying = [f for f in self.flying if f[3] < 1]
        self.shake_time = max(0, self.shake_time - dt)
        self.flash_time = max(0, self.flash_time - dt)

    def shake_offset(self):
        if self.shake_time <= 0:
            return 0, 0
        s = self.shake_strength
        return random.randint(-s, s), random.randint(-s, s)

    # ---------- desenhar ----------

    def draw_particles(self, screen, camera):
        for x, y, _, _, life, total, color in self.particles:
            size = max(1, round(3 * life / total))
            pygame.draw.rect(screen, color, (round(x - camera[0]), round(y - camera[1]), size, size))

    def draw_flying(self, screen):
        for image, start, end, t in self.flying:
            ease = 1 - (1 - t) ** 3  # começa rápido e freia no fim
            pos = start.lerp(end, ease)
            pos.y -= 60 * t * (1 - t) * 4 * 0.5  # faz um arco para cima
            scale = 1 + 0.5 * (1 - t)
            img = pygame.transform.rotozoom(image, 0, scale)
            screen.blit(img, img.get_rect(center=(round(pos.x), round(pos.y))))

    def draw_flash(self, screen):
        if self.flash_time <= 0:
            return
        overlay = pygame.Surface(screen.get_size())
        overlay.fill(self.flash_color)
        overlay.set_alpha(int(160 * self.flash_time / self.flash_total))
        screen.blit(overlay, (0, 0))
