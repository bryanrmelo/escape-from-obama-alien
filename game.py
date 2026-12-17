import asyncio
import math
import random
import sys
import pygame
import settings
from character import Character, RUN_SPEED
from enemy import Enemy, ENEMY_SPEED
from npc import NPC
from hud import Hud
from menu import Menu
from boss import Boss
from map import Map, MINIMAP_SCALE, TILE
from sound import Sound
from effects import Effects
from voice import Voice

TEXT_SPEED = 40  # letras por segundo no efeito máquina de escrever
# tom de voz de cada NPC, em semitons (positivo = mais agudo)
VOICE_PITCH = {'assessora': 5, 'seguranca': -6, 'cientista': 1}

# estados possíveis do jogo: só um deles vale por vez
MENU = 'menu'
ABOUT = 'about'
OPTIONS = 'options'
PLAYING = 'playing'
GAME_OVER = 'game_over'
VICTORY = 'victory'

# no navegador (pygbag) o Python roda como WebAssembly e sys.platform vale 'emscripten'
IS_WEB = sys.platform == 'emscripten'

# posição de cada item no HUD (na tela) depois de pego
HUD_SLOTS = [(208, 496), (240, 496), (272, 496)]


class Game:
    def __init__(self):
        pygame.init()
        self.config = settings.Settings()
        pygame.display.set_caption("Escape from Obama's Alien")
        self.screen = pygame.display.set_mode((self.config.resolution_x, self.config.resolution_y))
        self.clock = pygame.time.Clock()

        # fontes
        self.font = pygame.font.SysFont(None, 16)
        self.font_timer = pygame.font.SysFont(None, 12)
        self.font_menu = pygame.font.SysFont(None, 30)
        self.font_menu_small = pygame.font.SysFont(None, 22)
        self.font_huge = pygame.font.SysFont(None, 44)

        # objetos do jogo
        self.map = Map(self.config)
        self.character = Character()
        self.enemy = Enemy()
        self.boss = Boss(self.screen)
        self.npcs = [
            NPC('images/npc1.png', 'images/item1.png', 'assessora'),
            NPC('images/npc2.png', 'images/item2.png', 'seguranca'),
            NPC('images/npc3.png', 'images/item3.png', 'cientista'),
        ]
        self.hud = Hud()
        self.menu = Menu(self.screen)
        self.sound = Sound(self.config)
        self.fx = Effects()
        self.voice = Voice(volume=self.config.volume * 0.7)
        self.talking = None  # NPC com quem o jogador está falando
        self.voiced = 0  # quantas letras da fala já tiveram som
        self.time = 0  # tempo total, usado nas animações
        self.vignette = self.make_corner_glow(110)

        self.best_time = None  # melhor tempo de vitória nesta sessão
        self.new_record = False
        self.state = MENU
        self.language = self.config.language
        self.reset()

    def reset(self):
        # estado de uma partida; chamado no começo e ao jogar de novo depois do game over
        for npc in self.npcs:
            npc.line = 0
        self.character.stop()
        self.character.reset_stamina()
        self.enemy.velocity = ENEMY_SPEED
        self.enemy_spawned = False
        self.timer = self.config.game_timer
        self.elapsed = 0  # duração da partida, para o placar
        self.item_visible = [False] * len(self.npcs)  # item aparece depois de ver todas as falas do NPC
        self.item_taken = [False] * len(self.npcs)  # item foi para o HUD
        self.camera = (0, 0)
        self.step_timer = 0
        self.last_tick = None
        self.boss_announced = False
        self.fx.clear()

        self.place_everything()

    def place_everything(self):
        # jogador começa embaixo no Salão Oval; o chefe espera atrás da mesa
        self.character.rect.center = self.map.to_pixels((32, 27))
        self.boss.rect.center = self.map.to_pixels((32, 23))
        # cada NPC nasce numa sala diferente, sorteada entre as 10
        for npc, room in zip(self.npcs, random.sample(self.map.rooms, len(self.npcs))):
            npc.room = room
            spot = self.map.random_spot(room)
            npc.rect.center = self.map.to_pixels(spot)
            npc.rect_item.center = self.map.to_pixels(self.map.random_spot(room, avoid=spot, min_distance=3))

    # ---------- loop principal ----------

    async def run(self):
        # assíncrono por causa do navegador: o await devolve o controle para a página a cada quadro,
        # senão a aba trava. No computador funciona igual.
        while True:
            dt = self.clock.tick(60) / 1000  # segundos desde o último quadro
            self.handle_events()
            self.update(dt)
            self.draw()
            await asyncio.sleep(0)

    # ---------- eventos ----------

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            elif event.type == pygame.KEYDOWN:
                self.on_keydown(event.key)
            elif event.type == pygame.KEYUP:
                self.on_keyup(event.key)

    def back_key(self):
        return pygame.K_v if self.language == 'PT-BR' else pygame.K_b

    def on_keydown(self, key):
        if self.state == MENU:
            if key in (pygame.K_SPACE, pygame.K_a, pygame.K_o):
                self.sound.play('select')
            if key == pygame.K_SPACE:
                self.state = PLAYING
                self.sound.play_music()
            elif key == pygame.K_a:
                self.state = ABOUT
            elif key == pygame.K_o:
                self.state = OPTIONS
            elif key == pygame.K_q and not IS_WEB:  # numa aba do navegador não há o que fechar
                self.quit()

        elif self.state in (ABOUT, OPTIONS):
            if key == self.back_key():
                self.state = MENU

        elif self.state in (GAME_OVER, VICTORY):
            if key == pygame.K_SPACE:  # joga de novo
                self.sound.play('select')
                self.reset()
                self.state = PLAYING
                self.sound.play_music()

        elif self.state == PLAYING:
            if key == pygame.K_ESCAPE:
                self.state = MENU
                self.character.stop()
                self.sound.set_alien(0)
            elif key == pygame.K_e:
                self.interact(+1)
            elif key == pygame.K_t:
                self.interact(-1)
            elif key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.character.wants_run = True
            self.set_movement(key, True)

    def on_keyup(self, key):
        if self.state == PLAYING:
            self.set_movement(key, False)
            if key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.character.wants_run = False

    def set_movement(self, key, pressed):
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.character.move_right = pressed
        if key in (pygame.K_LEFT, pygame.K_a):
            self.character.move_left = pressed
        if key in (pygame.K_UP, pygame.K_w):
            self.character.move_up = pressed
        if key in (pygame.K_DOWN, pygame.K_s):
            self.character.move_down = pressed

    def interact(self, step):
        # E avança o diálogo / pega o item; T volta o diálogo
        for i, npc in enumerate(self.npcs):
            if self.character.rect.colliderect(npc.rect):
                old = npc.line
                npc.change_line(step, self.language)
                if npc.line != old:
                    self.start_text()
            if step > 0 and self.item_visible[i] and not self.item_taken[i] \
                    and self.character.rect.colliderect(npc.rect_item):
                self.item_taken[i] = True
                self.sound.play('pickup')
                self.fx.burst(npc.rect_item.center, (255, 220, 80), 24)
                self.fx.fly(npc.image_item, self.to_screen(npc.rect_item).center, HUD_SLOTS[i])

    # ---------- atualização ----------

    def update(self, dt):
        self.time += dt
        self.fx.update(dt)
        if self.state != PLAYING:
            return
        self.elapsed += dt
        if self.timer > 0:
            self.timer -= dt
            # tique nos últimos 3 segundos
            second = int(self.timer) + 1
            if second <= 3 and second != self.last_tick:
                self.last_tick = second
                self.sound.play('tick')
        self.character.update(self.map)
        self.character.update_stamina(dt)
        self.character.animate(dt)

        # som de passo enquanto anda (mais rápido correndo)
        if self.character.moving:
            self.step_timer -= dt
            if self.step_timer <= 0:
                self.sound.play('step')
                self.step_timer = 0.2 if self.character.running() else 0.3
        else:
            self.step_timer = 0

        if self.boss_active() and not self.boss_announced:
            self.boss_announced = True
            self.enemy.velocity = RUN_SPEED  # com os 3 itens o alien fica tão rápido quanto você correndo
            self.sound.play('boss')
            self.fx.shake(0.6, 5)
            self.fx.flash((120, 0, 160), 0.5)
            self.fx.burst(self.boss.rect.center, (180, 60, 255), 40)

        if self.enemy_active():
            if not self.enemy_spawned:
                self.spawn_enemy()
            if self.timer <= 0:
                self.enemy.update(self.character, self.map, dt)
            # som do alien: mais alto quanto mais perto; longe ainda dá para ouvir baixinho
            dist = pygame.Vector2(self.enemy.rect.center).distance_to(self.character.rect.center)
            closeness = max(0.0, 1 - dist / 700)
            self.sound.set_alien(0.06 + 0.19 * closeness ** 1.5)

        for i, npc in enumerate(self.npcs):
            if not self.item_visible[i] and self.talking is npc and npc.finished(self.language) and \
                    self.voiced >= len(npc.dialogue_text(self.language)):
                # o item surge quando a última fala termina de aparecer
                self.item_visible[i] = True
                self.sound.play('select')
                self.fx.burst(npc.rect_item.center, (255, 240, 150), 20)
        self.update_voice()

        # colisões que acabam o jogo (só valem quando o inimigo/chefe está na tela)
        # tocar o chefe com os 3 itens é o objetivo; o alien encostar é derrota
        if self.boss_active() and self.boss.rect.colliderect(self.character.rect):
            self.victory()
        elif self.enemy_active() and self.enemy.rect.colliderect(self.character.rect):
            self.game_over()

        self.update_camera()

    def start_text(self):
        # reinicia a máquina de escrever (e a voz) da fala atual
        self.fx.text_start = self.time
        self.voiced = 0

    def update_voice(self):
        # fala mumble: um blip a cada 2 letras que aparecem na tela
        npc = next((n for n in self.npcs if self.character.rect.colliderect(n.rect)), None)
        if npc is not self.talking:
            self.talking = npc
            self.start_text()
        if not npc:
            return
        text = npc.dialogue_text(self.language)
        shown = min(int((self.time - self.fx.text_start) * TEXT_SPEED), len(text))
        while self.voiced < shown:
            if self.voiced % 2 == 0:
                self.voice.say(text[self.voiced], VOICE_PITCH[npc.dialogue_key])
            self.voiced += 1

    def spawn_enemy(self):
        # o alienígena aparece na sala mais longe do jogador
        px, py = self.character.rect.center
        room = max(self.map.rooms, key=lambda r: (self.map.to_pixels(r.center)[0] - px) ** 2 + (self.map.to_pixels(r.center)[1] - py) ** 2)
        self.enemy.place(self.map.to_pixels(room.center))
        self.enemy_spawned = True
        self.sound.play('alien')
        self.fx.shake(0.4, 4)
        self.fx.flash((0, 255, 80), 0.35)
        self.fx.burst(self.enemy.rect.center, (0, 255, 80), 30)

    def victory(self):
        self.state = VICTORY
        self.character.stop()
        self.sound.stop_music()
        self.sound.set_alien(0)
        self.sound.play('victory')
        self.fx.flash((255, 230, 120), 0.6)
        self.new_record = self.best_time is None or self.elapsed < self.best_time
        if self.new_record:
            self.best_time = self.elapsed

    def game_over(self):
        self.state = GAME_OVER
        self.character.stop()
        self.sound.stop_music()
        self.sound.set_alien(0)
        self.sound.play('game_over')
        self.fx.flash((255, 0, 0), 0.6)

    def update_camera(self):
        # câmera centrada no jogador, sem sair das bordas do mapa
        sw, sh = self.screen.get_size()
        mw, mh = self.map.pixel_size()
        x = min(max(self.character.rect.centerx - sw // 2, 0), mw - sw)
        y = min(max(self.character.rect.centery - sh // 2, 0), mh - sh)
        ox, oy = self.fx.shake_offset()
        self.camera = (x + ox, y + oy)

    def enemy_active(self):
        return self.timer <= 1

    def boss_active(self):
        return all(self.item_taken)

    # ---------- desenho ----------

    def draw(self):
        if self.state == MENU:
            self.menu.draw(self.font_menu, self.config.black, self.language)
        elif self.state == ABOUT:
            self.menu.draw_about(self.font_menu, self.font_menu_small, self.config.black, self.language)
        elif self.state == OPTIONS:
            self.menu.draw_options(self.font_menu, self.font_menu_small, self.config.black, self.language)
        elif self.state == GAME_OVER:
            self.menu.game_over_screen(self.language, self.font, self.font_huge, self.config.black)
            self.draw_score(230, self.config.black)
        elif self.state == VICTORY:
            self.draw_victory()
        else:
            self.draw_world()
        self.fx.draw_flash(self.screen)

        pygame.mouse.set_visible(self.state != PLAYING)
        if self.state != PLAYING:
            self.menu.mouse_collision(pygame.mouse.get_pos())
        pygame.display.flip()

    def to_screen(self, rect):
        # converte posição no mapa para posição na tela
        return rect.move(-self.camera[0], -self.camera[1])

    def draw_world(self):
        self.update_camera()
        self.map.draw(self.screen, self.camera)
        for i, npc in enumerate(self.npcs):
            if self.item_visible[i] and not self.item_taken[i]:
                # item flutua e brilha
                bob = round(math.sin(self.time * 4 + i) * 3)
                item_rect = self.to_screen(npc.rect_item).move(0, bob)
                glow = 40 + 30 * (1 + math.sin(self.time * 6 + i))
                pygame.draw.circle(self.screen, (255, 230, 120), item_rect.center, 10 + bob // 2, 1)
                self.screen.blit(npc.image_item, item_rect)
                self.fx.sparkle(npc.rect_item.center, glow)
            # NPC "respira" (sobe e desce 1 pixel)
            breath = round(math.sin(self.time * 2.5 + i * 2))
            self.screen.blit(npc.image, self.to_screen(npc.rect).move(0, breath))
        if self.boss_active():
            pulse = 1 + 0.06 * math.sin(self.time * 5)
            img = pygame.transform.rotozoom(self.boss.image, 0, pulse)
            self.screen.blit(img, img.get_rect(center=self.to_screen(self.boss.rect).center))
        self.screen.blit(self.character.image, self.to_screen(self.character.rect).move(0, -self.character.bob))
        if self.enemy_active():
            wobble = round(math.sin(self.time * 12) * 2)
            self.screen.blit(self.enemy.image, self.to_screen(self.enemy.rect).move(0, wobble))
        self.fx.draw_particles(self.screen, self.camera)
        if self.enemy_active() and self.timer <= 0:
            self.draw_alien_warning()

        # textos: diálogos e aviso de item
        for i, npc in enumerate(self.npcs):
            if self.character.rect.colliderect(npc.rect):
                text = npc.dialogue_text(self.language)
                shown = int((self.time - self.fx.text_start) * TEXT_SPEED)
                self.draw_text(text[:max(shown, 1)], self.to_screen(npc.rect).midtop)
            if self.item_visible[i] and not self.item_taken[i] and self.character.rect.colliderect(npc.rect_item):
                self.draw_text('Pegar (E)' if self.language == 'PT-BR' else 'Take (E)', self.to_screen(npc.rect_item).midtop)

        # HUD (fica parado na tela)
        self.hud.draw_lines(self.screen)
        for i, npc in enumerate(self.npcs):
            if self.item_taken[i]:
                self.screen.blit(npc.image_item, npc.image_item.get_rect(center=HUD_SLOTS[i]))
        self.fx.draw_flying(self.screen)
        self.draw_timer()
        self.draw_stamina()
        self.draw_minimap()

    def draw_minimap(self):
        # minimapa no canto inferior direito, só com você e o chefe
        mini = self.map.minimap
        sw, sh = self.screen.get_size()
        origin = (sw - mini.get_width() - 6, sh - mini.get_height() - 6)
        self.screen.blit(mini, origin)

        def dot(pixel_pos, color, size=3):
            x = origin[0] + pixel_pos[0] * MINIMAP_SCALE // TILE
            y = origin[1] + pixel_pos[1] * MINIMAP_SCALE // TILE
            pygame.draw.rect(self.screen, color, (x - size // 2, y - size // 2, size, size))

        if self.boss_active():
            dot(self.boss.rect.center, (190, 80, 255), 4)
        if int(self.time * 4) % 2:  # você pisca
            dot(self.character.rect.center, (255, 255, 255), 4)

    def draw_stamina(self):
        # barra de stamina no canto inferior esquerdo; fica vermelha quando esgota
        c = self.character
        x, y, w, h = 8, self.screen.get_height() - 16, 90, 8
        label = self.font_timer.render('Stamina', True, self.config.white)
        pygame.draw.rect(self.screen, self.config.black, (x - 3, y - 14, w + 6, h + 17))
        self.screen.blit(label, (x, y - 11))
        pygame.draw.rect(self.screen, (60, 60, 60), (x, y, w, h))
        if c.exhausted:
            color = (220, 50, 50) if int(self.time * 6) % 2 else (120, 30, 30)
        else:
            color = (80, 200, 255) if c.stamina > 0.3 else (255, 180, 40)
        pygame.draw.rect(self.screen, color, (x, y, round(w * c.stamina), h))
        pygame.draw.rect(self.screen, self.config.white, (x, y, w, h), 1)

    def draw_timer(self):
        # relógio no canto com caixa escura atrás, para ler sobre qualquer textura.
        # Nos últimos 3 segundos pisca em vermelho e cresce
        if 0 < self.timer <= 3:
            color = (255, 60, 60) if int(self.time * 6) % 2 else self.config.white
            scale = 1 + 0.3 * (self.timer % 1)
            seconds = int(self.timer) + 1
        else:
            color, scale, seconds = self.config.white, 1, int(self.timer)
        text = ('Tempo: ' if self.language == 'PT-BR' else 'Time: ') + str(seconds)
        label = self.font.render(text, True, color)
        if scale != 1:
            label = pygame.transform.rotozoom(label, 0, scale)
        rect = label.get_rect(topright=(self.screen.get_width() - 6, 4))
        box = rect.inflate(8, 4)
        pygame.draw.rect(self.screen, self.config.black, box)
        pygame.draw.rect(self.screen, self.config.white, box, 1)
        self.screen.blit(label, rect)

    def make_corner_glow(self, size):
        # mancha vermelha num quarto de círculo, forte no canto (0, 0) e sumindo para dentro
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        for y in range(size):
            for x in range(size):
                d = math.hypot(x, y) / size
                if d < 1:
                    surf.set_at((x, y), (200, 0, 0, int(190 * (1 - d) ** 2)))
        return surf

    def draw_alien_warning(self):
        enemy = pygame.Vector2(self.enemy.rect.center)
        dist = enemy.distance_to(self.character.rect.center)

        # vinheta só nos 4 cantos da tela: cresce conforme ele chega (raio de 20 a 110 px).
        # As bordas e o resto do chão ficam com a cor normal
        closeness = max(0.0, 1 - dist / 300)
        if closeness > 0:
            pulse = 0.9 + 0.1 * math.sin(self.time * (4 + 8 * closeness))
            radius = max(2, int((20 + 90 * closeness) * pulse))
            glow = pygame.transform.smoothscale(self.vignette, (radius, radius))
            w, h = self.screen.get_size()
            self.screen.blit(glow, (0, 0))
            self.screen.blit(pygame.transform.flip(glow, True, False), (w - radius, 0))
            self.screen.blit(pygame.transform.flip(glow, False, True), (0, h - radius))
            self.screen.blit(pygame.transform.flip(glow, True, True), (w - radius, h - radius))

        # seta na borda da tela apontando para o alien quando ele está fora da visão
        on_screen = self.to_screen(self.enemy.rect)
        if self.screen.get_rect().colliderect(on_screen):
            return
        center = pygame.Vector2(self.screen.get_rect().center)
        direction = pygame.Vector2(on_screen.center) - center
        if direction.length() == 0:
            return
        direction = direction.normalize()
        # empurra o ponto até a borda (com margem de 20 px)
        half_w, half_h = center.x - 20, center.y - 20
        t = min(half_w / abs(direction.x) if direction.x else 1e9, half_h / abs(direction.y) if direction.y else 1e9)
        tip = center + direction * t
        side = direction.rotate(90)
        color = (255, 60, 60) if int(self.time * 4) % 2 else (255, 150, 150)
        points = [tip + direction * 8, tip - direction * 6 + side * 7, tip - direction * 6 - side * 7]
        pygame.draw.polygon(self.screen, color, points)
        pygame.draw.polygon(self.screen, self.config.black, points, 1)

    def format_time(self, seconds):
        return f'{int(seconds // 60)}:{int(seconds % 60):02d}'

    def draw_score(self, y, color):
        # placar: tempo de partida, itens e melhor tempo
        pt = self.language == 'PT-BR'
        items = sum(self.item_taken)
        lines = [
            ('Tempo: ' if pt else 'Time: ') + self.format_time(self.elapsed),
            ('Itens: ' if pt else 'Items: ') + f'{items}/{len(self.npcs)}',
        ]
        if self.best_time is not None:
            lines.append(('Melhor tempo: ' if pt else 'Best time: ') + self.format_time(self.best_time))
        cx = self.screen.get_width() // 2
        for k, text in enumerate(lines):
            label = self.font_menu_small.render(text, True, color)
            self.screen.blit(label, label.get_rect(center=(cx, y + k * 24)))

    def draw_victory(self):
        pt = self.language == 'PT-BR'
        self.screen.fill((15, 20, 45))
        cx = self.screen.get_width() // 2
        # estrelinhas piscando no fundo
        for k in range(40):
            x = (k * 97) % self.screen.get_width()
            y = (k * 53 + 20) % self.screen.get_height()
            if math.sin(self.time * 3 + k) > 0:
                pygame.draw.rect(self.screen, (255, 240, 150), (x, y, 2, 2))
        title = 'Você venceu!' if pt else 'You win!'
        scale = 1 + 0.05 * math.sin(self.time * 4)
        label = pygame.transform.rotozoom(self.font_huge.render(title, True, (255, 220, 80)), 0, scale)
        self.screen.blit(label, label.get_rect(center=(cx, 150)))
        self.draw_score(230, self.config.white)
        if self.new_record:
            rec = self.font_menu_small.render('Novo recorde!' if pt else 'New record!', True, (120, 255, 120))
            if int(self.time * 3) % 2:
                self.screen.blit(rec, rec.get_rect(center=(cx, 310)))
        hint = self.font.render('Aperte espaço para jogar de novo' if pt else 'Press space to play again', True, self.config.white)
        rect = hint.get_rect(center=(cx, 380))
        self.screen.blit(hint, rect)
        pygame.draw.rect(self.screen, self.config.white, rect.inflate(10, 6), 1)

    def draw_text(self, text, anchor):
        # texto branco centralizado acima do ponto, com caixa escura atrás, sem sair da tela
        if not text:
            return
        label = self.font.render(text, True, self.config.white)
        rect = label.get_rect(midbottom=(anchor[0], anchor[1] - 4))
        rect.clamp_ip(self.screen.get_rect().inflate(-6, -4))
        pygame.draw.rect(self.screen, self.config.black, rect.inflate(6, 4))
        self.screen.blit(label, rect)

    def quit(self):
        pygame.quit()
        sys.exit()
