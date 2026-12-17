import asyncio
import random
import sys
import pygame
import settings
from character import Character, WALK_SPEED, RUN_SPEED
from enemy import Enemy
from npc import NPC
from hud import Hud
from menu import Menu
from boss import Boss
from map import Map

# estados possíveis do jogo: só um deles vale por vez
MENU = 'menu'
ABOUT = 'about'
OPTIONS = 'options'
PLAYING = 'playing'
GAME_OVER = 'game_over'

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

        self.state = MENU
        self.language = self.config.language
        self.reset()

    def reset(self):
        # estado de uma partida; chamado no começo e ao jogar de novo depois do game over
        for npc in self.npcs:
            npc.line = 0
        self.character.stop()
        self.enemy_spawned = False
        self.timer = self.config.game_timer
        self.item_visible = [False] * len(self.npcs)  # item aparece depois de falar com o NPC
        self.item_taken = [False] * len(self.npcs)  # item foi para o HUD
        self.camera = (0, 0)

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
            if key == pygame.K_SPACE:
                self.state = PLAYING
            elif key == pygame.K_a:
                self.state = ABOUT
            elif key == pygame.K_o:
                self.state = OPTIONS
            elif key == pygame.K_q and not IS_WEB:  # numa aba do navegador não há o que fechar
                self.quit()

        elif self.state in (ABOUT, OPTIONS):
            if key == self.back_key():
                self.state = MENU

        elif self.state == GAME_OVER:
            if key == pygame.K_SPACE:  # joga de novo
                self.reset()
                self.state = PLAYING

        elif self.state == PLAYING:
            if key == pygame.K_ESCAPE:
                self.state = MENU
                self.character.stop()
            elif key == pygame.K_e:
                self.interact(+1)
            elif key == pygame.K_t:
                self.interact(-1)
            elif key == pygame.K_LSHIFT:
                self.character.velocity = RUN_SPEED
            self.set_movement(key, True)

    def on_keyup(self, key):
        if self.state == PLAYING:
            self.set_movement(key, False)
            if key == pygame.K_LSHIFT:
                self.character.velocity = WALK_SPEED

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
                npc.change_line(step, self.language)
            if step > 0 and self.item_visible[i] and not self.item_taken[i] \
                    and self.character.rect.colliderect(npc.rect_item):
                self.item_taken[i] = True

    # ---------- atualização ----------

    def update(self, dt):
        if self.state != PLAYING:
            return
        if self.timer > 0:
            self.timer -= dt
        self.character.update(self.map)

        if self.enemy_active():
            if not self.enemy_spawned:
                self.spawn_enemy()
            if self.timer <= 0:
                self.enemy.update(self.character, self.map, dt)

        for i, npc in enumerate(self.npcs):
            if self.character.rect.colliderect(npc.rect):
                self.item_visible[i] = True

        # colisões que acabam o jogo (só valem quando o inimigo/chefe está na tela)
        if self.enemy_active() and self.enemy.rect.colliderect(self.character.rect):
            self.state = GAME_OVER
        if self.boss_active() and self.boss.rect.colliderect(self.character.rect):
            self.state = GAME_OVER

        self.update_camera()

    def spawn_enemy(self):
        # o alienígena aparece na sala mais longe do jogador
        px, py = self.character.rect.center
        room = max(self.map.rooms, key=lambda r: (self.map.to_pixels(r.center)[0] - px) ** 2 + (self.map.to_pixels(r.center)[1] - py) ** 2)
        self.enemy.place(self.map.to_pixels(room.center))
        self.enemy_spawned = True

    def update_camera(self):
        # câmera centrada no jogador, sem sair das bordas do mapa
        sw, sh = self.screen.get_size()
        mw, mh = self.map.pixel_size()
        x = min(max(self.character.rect.centerx - sw // 2, 0), mw - sw)
        y = min(max(self.character.rect.centery - sh // 2, 0), mh - sh)
        self.camera = (x, y)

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
        else:
            self.draw_world()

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
                self.screen.blit(npc.image_item, self.to_screen(npc.rect_item))
            self.screen.blit(npc.image, self.to_screen(npc.rect))
        if self.boss_active():
            self.screen.blit(self.boss.image, self.to_screen(self.boss.rect))
        self.screen.blit(self.character.image, self.to_screen(self.character.rect))
        if self.enemy_active():
            self.screen.blit(self.enemy.image, self.to_screen(self.enemy.rect))

        # textos: diálogos e aviso de item
        for i, npc in enumerate(self.npcs):
            if self.character.rect.colliderect(npc.rect):
                self.draw_text(npc.dialogue_text(self.language), self.to_screen(npc.rect).midtop)
            if self.item_visible[i] and not self.item_taken[i] and self.character.rect.colliderect(npc.rect_item):
                self.draw_text('Pegar (E)' if self.language == 'PT-BR' else 'Take (E)', self.to_screen(npc.rect_item).midtop)

        # HUD (fica parado na tela)
        self.hud.draw_lines(self.screen)
        for i, npc in enumerate(self.npcs):
            if self.item_taken[i]:
                self.screen.blit(npc.image_item, npc.image_item.get_rect(center=HUD_SLOTS[i]))
        self.screen.blit(self.font_timer.render('Tempo:' + str(int(self.timer)), True, self.config.white), (475, 0))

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
