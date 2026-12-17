import asyncio
import math
import random
import sys
import pygame
import settings
from character import Character, RUN_SPEED
from enemy import Enemy, ENEMY_SPEED, ATTACK_ANIM, ATTACK_PAUSE, VIEW_RANGE, VIEW_ANGLE, CHASE, SEARCH, PATROL as PATROL_STATE, HEAR_RANGE, TOUCH_RANGE
from npc import NPC
from hud import Hud
from menu import Menu
from boss import Boss
from levels import LEVELS
from map import Map, MINIMAP_SCALE, TILE
from sound import Sound
from effects import Effects
from voice import Voice
from leaderboard import Leaderboard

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
LEVEL_SELECT = 'level_select'
NAME_ENTRY = 'name_entry'  # digitando o nome para o ranking online
RANKING = 'ranking'  # top 10 da fase
NAME_MAX = 12

# no navegador (pygbag) o Python roda como WebAssembly e sys.platform vale 'emscripten'
IS_WEB = sys.platform == 'emscripten'

# posição de cada item no HUD (na tela) depois de pego
# inventário: painel no meio de baixo da tela com 3 espaços (centro de cada um)
SLOT_SIZE = 40
SLOT_GAP = 46  # distância entre os centros dos espaços
MAX_LIVES = 3
INVULNERABLE_TIME = 2.4  # depois de levar dano, fica piscando e não toma outro golpe (um pouco mais que o atordoamento do alien)
KNOCKBACK = 40  # pixels que o jogador é empurrado pelo golpe
SLASH_TIME = 0.3  # duração do risco das garras
HEART = [  # coração em pixel art (cada caractere = 3x3 px)
    '.XX.XX.',
    'XXXXXXX',
    'XXXXXXX',
    '.XXXXX.',
    '..XXX..',
    '...X...',
]
FLY_TIME = 0.5  # tempo que o item leva voando até o inventário (ver effects.fly)


class Game:
    def __init__(self):
        # buffer de áudio maior: no navegador um buffer pequeno não dá conta e o som picota/estala
        pygame.mixer.pre_init(44100, -16, 2, 2048 if IS_WEB else 1024)
        pygame.init()
        self.config = settings.Settings()
        pygame.display.set_caption("Escape from Obama's Alien")
        # No computador a tela segue o monitor: mesma proporção, ocupando tudo, e o jogo mostra
        # mais do mapa. Cada pixel do jogo vira um bloco inteiro de pixels do monitor (2x2 num
        # 1920x1080, por ex.), então a arte continua nítida. F11 alterna tela cheia/janela.
        # No navegador o pygbag ajusta o canvas à página, então lá fica em 512x512.
        page_size = (self.config.resolution_x, self.config.resolution_y)
        if IS_WEB:
            self.screen = pygame.display.set_mode(page_size)
        else:
            self.screen = pygame.display.set_mode(self.logical_size(page_size), pygame.SCALED | pygame.FULLSCREEN)
        # menus e telas de fim são desenhados numa "página" 512x512 centralizada na tela
        self.page = pygame.Surface(page_size)
        self.debug = False  # F3 liga/desliga a visão de debug da IA do alien (inclui o cone de visão)
        self.cone_layer = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)  # camada do cone de visão
        self.clock = pygame.time.Clock()

        # fontes
        self.font = pygame.font.SysFont(None, 16)
        self.font_timer = pygame.font.SysFont(None, 12)
        self.font_menu = pygame.font.SysFont(None, 30)
        self.font_menu_small = pygame.font.SysFont(None, 22)
        self.font_huge = pygame.font.SysFont(None, 44)

        # objetos do jogo
        self.maps = [Map(self.config, level) for level in LEVELS]  # montados uma vez só
        self.level = 0
        self.map = self.maps[0]
        self.character = Character()
        self.enemy = Enemy()
        self.boss = Boss(self.screen)
        self.npcs = [
            NPC('images/npc1.png', 'images/item1.png', 'assessora'),
            NPC('images/npc2.png', 'images/item2.png', 'seguranca'),
            NPC('images/npc3.png', 'images/item3.png', 'cientista'),
        ]
        self.hud = Hud()
        # silhueta escura de cada item, mostrada no espaço vazio do inventário
        self.silhouettes = []
        for npc in self.npcs:
            shadow = npc.image_item.copy()
            shadow.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
            shadow.fill((70, 70, 85, 0), special_flags=pygame.BLEND_RGBA_ADD)
            shadow.set_alpha(110)
            self.silhouettes.append(shadow)
        self.menu = Menu(self.page)
        self.sound = Sound(self.config)
        self.fx = Effects()
        self.voice = Voice(volume=self.config.volume * 0.7)
        self.talking = None  # NPC com quem o jogador está falando
        self.voiced = 0  # quantas letras da fala já tiveram som
        self.time = 0  # tempo total, usado nas animações
        self.vignette = self.make_corner_glow(110)

        self.best_times = {}  # fase -> melhor tempo de vitória nesta sessão
        self.new_record = False
        self.leaderboard = Leaderboard()
        self.player_name = ''  # lembrado entre partidas
        self.submitted = False  # já enviou o tempo desta vitória
        self.state = MENU
        self.language = self.config.language
        self.reset()

    def start_level(self):
        self.sound.play('select')
        self.map = self.maps[self.level]
        self.reset()
        self.state = PLAYING
        self.sound.play_music()

    def reset(self):
        # estado de uma partida; chamado no começo e ao jogar de novo depois do game over
        for npc in self.npcs:
            npc.line = 0
        self.character.stop()
        self.character.reset_stamina()
        self.enemy.velocity = ENEMY_SPEED * LEVELS[self.level]['enemy_speed']
        self.enemy_spawned = False
        self.timer = LEVELS[self.level]['timer']
        self.elapsed = 0  # duração da partida, para o placar
        self.item_visible = [False] * len(self.npcs)  # item aparece depois de ver todas as falas do NPC
        self.item_taken = [False] * len(self.npcs)  # item foi para o HUD
        self.lives = MAX_LIVES
        self.invulnerable = 0
        self.hurt_time = -10  # quando levou o último golpe (para as animações)
        self.slash_pos = None
        self.item_time = [0.0] * len(self.npcs)  # quando cada item foi pego (para a animação)
        self.camera = (0, 0)
        self.step_timer = 0
        self.last_tick = None
        self.boss_announced = False
        self.fx.clear()

        self.place_everything()

    def place_everything(self):
        # jogador começa embaixo no Salão Oval; o chefe espera atrás da mesa
        self.character.rect.center = self.map.to_pixels(self.map.start)
        self.boss.rect.center = self.map.to_pixels(self.map.boss_spot)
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
                self.on_keydown(event.key, event.unicode)
            elif event.type == pygame.KEYUP:
                self.on_keyup(event.key)

    def back_key(self):
        return pygame.K_v if self.language == 'PT-BR' else pygame.K_b

    def on_keydown(self, key, char=''):
        if key == pygame.K_F3:
            self.debug = not self.debug
            return
        if key == pygame.K_F11 and not IS_WEB:
            pygame.display.toggle_fullscreen()
            return
        if self.state == MENU:
            if key in (pygame.K_SPACE, pygame.K_a, pygame.K_o):
                self.sound.play('select')
            if key == pygame.K_SPACE:
                self.state = LEVEL_SELECT
            elif key == pygame.K_a:
                self.state = ABOUT
            elif key == pygame.K_o:
                self.state = OPTIONS
            elif key == pygame.K_q and not IS_WEB:  # numa aba do navegador não há o que fechar
                self.quit()

        elif self.state == LEVEL_SELECT:
            count = len(LEVELS)
            if key in (pygame.K_LEFT, pygame.K_a):
                self.level = (self.level - 1) % count
                self.sound.play('select')
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.level = (self.level + 1) % count
                self.sound.play('select')
            elif pygame.K_1 <= key < pygame.K_1 + count:
                self.level = key - pygame.K_1
                self.sound.play('select')
            elif key in (pygame.K_SPACE, pygame.K_RETURN):
                self.start_level()
            elif key == pygame.K_r and self.leaderboard.enabled:
                self.open_ranking()
            elif key in (pygame.K_ESCAPE, self.back_key()):
                self.state = MENU

        elif self.state == NAME_ENTRY:
            if key == pygame.K_RETURN and self.player_name.strip():
                self.player_name = self.player_name.strip()
                self.leaderboard.submit(self.player_name, self.level, self.elapsed)
                self.submitted = True
                self.sound.play('select')
                self.state = RANKING
            elif key == pygame.K_BACKSPACE:
                self.player_name = self.player_name[:-1]
            elif key == pygame.K_ESCAPE:
                self.state = VICTORY
            elif char.isprintable() and char and len(self.player_name) < NAME_MAX:
                self.player_name += char

        elif self.state == RANKING:
            if key == pygame.K_SPACE:
                self.start_level()
            elif key in (pygame.K_ESCAPE, self.back_key()):
                self.sound.play('select')
                self.state = LEVEL_SELECT

        elif self.state in (ABOUT, OPTIONS):
            if key == self.back_key():
                self.state = MENU

        elif self.state in (GAME_OVER, VICTORY):
            if key == pygame.K_RETURN and self.state == VICTORY and self.leaderboard.enabled and not self.submitted:
                self.sound.play('select')
                self.state = NAME_ENTRY
            elif key == pygame.K_SPACE:  # joga de novo a mesma fase
                self.start_level()
            elif key == pygame.K_ESCAPE:  # volta para escolher outra fase
                self.sound.play('select')
                self.state = LEVEL_SELECT

        elif self.state == PLAYING:
            if key == pygame.K_ESCAPE:
                self.state = MENU
                self.character.stop()
                self.sound.reset_mix()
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
                self.item_time[i] = self.time
                self.sound.play('pickup')
                self.fx.burst(npc.rect_item.center, (255, 220, 80), 24)
                self.fx.fly(npc.image_item, self.to_screen(npc.rect_item).center, self.slot_center(i))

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
            self.enemy.velocity = RUN_SPEED * 1.05  # com os 3 itens o alien fica mais rápido que você correndo
            self.sound.play('boss')
            self.fx.shake(0.6, 5)
            self.fx.flash((120, 0, 160), 0.5)
            self.fx.burst(self.boss.rect.center, (180, 60, 255), 40)

        if self.enemy_active():
            if not self.enemy_spawned:
                self.spawn_enemy()
            if self.timer <= 0:
                self.enemy.update(self.character, self.map, dt, self.time)
                if self.enemy.just_spotted:  # te achou: som de alerta
                    self.enemy.just_spotted = False
                    self.sound.play('spot')
                if self.enemy.suspect_started:  # começou a desconfiar
                    self.enemy.suspect_started = False
                    self.sound.play('suspect')
            # som do alien: mais alto quanto mais perto; longe ainda dá para ouvir baixinho
            dist = pygame.Vector2(self.enemy.rect.center).distance_to(self.character.rect.center)
            closeness = max(0.0, 1 - dist / 700)
            # som do alien só na perseguição (com fade); a música de fundo sai enquanto isso
            chasing = self.timer <= 0 and self.enemy.state == CHASE
            self.sound.update_mix(dt, chasing, 0.2 + 0.4 * closeness ** 1.5)
        else:
            self.sound.update_mix(dt, False, 0)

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
        elif self.enemy_active() and self.timer <= 0 and self.invulnerable <= 0 and \
                self.enemy.can_attack() and self.enemy.rect.colliderect(self.character.rect):
            self.hit_player()
        self.invulnerable = max(0, self.invulnerable - dt)

        self.update_camera()

    def draw_suspicion(self):
        # medidor de suspeita embaixo dos corações; cheio e piscando quando ele te persegue
        if not (self.enemy_active() and self.timer <= 0):
            return
        enemy = self.enemy
        level = 1.0 if enemy.state == CHASE else enemy.suspicion
        if level <= 0:
            return
        x, y, w = 8, 32, 74
        chasing = enemy.state == CHASE
        blink = int(self.time * 8) % 2
        color = ((255, 60, 60) if blink else (170, 30, 30)) if chasing else (255, int(200 - 150 * level), 40)
        pygame.draw.rect(self.screen, (0, 0, 0), (x - 3, y - 2, w + 6, 24), border_radius=3)
        text = ('PERSEGUINDO' if chasing else 'SUSPEITA') if self.language == 'PT-BR' else ('CHASING' if chasing else 'SUSPICION')
        self.screen.blit(self.font_timer.render(text, True, color), (x, y))
        pygame.draw.rect(self.screen, (60, 40, 40), (x, y + 12, w, 6))
        pygame.draw.rect(self.screen, color, (x, y + 12, round(w * level), 6))

    def hit_player(self):
        # golpe do alien: perde um coração, é empurrado para trás e o alien fica parado 1 s
        self.lives -= 1
        self.enemy.attack()
        self.invulnerable = INVULNERABLE_TIME
        self.hurt_time = self.time
        self.slash_pos = self.character.rect.center
        self.sound.play('attack')
        self.sound.play('hurt')
        self.fx.shake(0.3, 6)
        self.fx.flash((255, 0, 0), 0.25)
        self.fx.burst(self.character.rect.center, (220, 30, 40), 22)
        self.knockback()
        if self.lives <= 0:
            self.game_over()

    def knockback(self):
        # empurra o jogador para longe do alien, um pixel por vez, parando na parede
        away = pygame.Vector2(self.character.rect.center) - pygame.Vector2(self.enemy.rect.center)
        if away.length() == 0:
            away = pygame.Vector2(0, 1)
        away = away.normalize()
        pos = pygame.Vector2(self.character.rect.topleft)
        for _ in range(KNOCKBACK):
            pos += away
            moved = self.character.rect.copy()
            moved.topleft = (round(pos.x), round(pos.y))
            if self.map.blocked(moved):
                break
            self.character.rect = moved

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
        self.sound.reset_mix()
        self.sound.play('victory')
        self.fx.flash((255, 230, 120), 0.6)
        best = self.best_times.get(self.level)
        self.new_record = best is None or self.elapsed < best
        self.submitted = False
        if self.new_record:
            self.best_times[self.level] = self.elapsed

    def game_over(self):
        self.state = GAME_OVER
        self.character.stop()
        self.sound.stop_music()
        self.sound.reset_mix()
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

    @staticmethod
    def logical_size(page_size):
        # maior escala inteira que ainda deixa pelo menos 512 de altura; a largura sai da proporção
        mw, mh = pygame.display.get_desktop_sizes()[0]
        scale = max(1, mh // page_size[1])
        return max(page_size[0], mw // scale), max(page_size[1], mh // scale)

    def page_origin(self):
        sw, sh = self.screen.get_size()
        pw, ph = self.page.get_size()
        return (sw - pw) // 2, (sh - ph) // 2

    def draw(self):
        if self.state == PLAYING:
            self.draw_world()
        else:
            # desenha a tela na página 512x512 e centraliza, pintando as sobras com a cor do fundo
            ox, oy = self.page_origin()  # calculado antes de trocar self.screen pela página
            screen = self.screen
            self.screen = self.page
            self.draw_page()
            mouse = pygame.mouse.get_pos()
            self.menu.mouse_collision((mouse[0] - ox, mouse[1] - oy))
            self.screen = screen
            self.screen.fill(self.page.get_at((0, self.page.get_height() - 1)))
            self.screen.blit(self.page, (ox, oy))
        self.fx.draw_flash(self.screen)
        pygame.mouse.set_visible(self.state != PLAYING)
        pygame.display.flip()

    def draw_page(self):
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
        elif self.state == LEVEL_SELECT:
            self.draw_level_select()
        elif self.state == NAME_ENTRY:
            self.draw_name_entry()
        elif self.state == RANKING:
            self.draw_ranking()

    def to_screen(self, rect):
        # converte posição no mapa para posição na tela
        return rect.move(-self.camera[0], -self.camera[1])

    def draw_world(self):
        self.update_camera()
        self.map.draw(self.screen, self.camera)
        if self.debug and self.enemy_active() and self.timer <= 0:  # o cone só aparece no debug
            self.draw_vision_cone()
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
        # piscando enquanto está invulnerável depois de um golpe
        if self.invulnerable <= 0 or int(self.time * 12) % 2:
            self.screen.blit(self.character.image, self.to_screen(self.character.rect).move(0, -self.character.bob))
        if self.enemy_active():
            self.draw_enemy()
            if self.timer <= 0:
                self.draw_alert()
                if self.debug:
                    self.draw_ai_debug()
        self.draw_slash()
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
        self.draw_inventory()
        self.fx.draw_flying(self.screen)
        self.draw_timer()
        self.draw_stamina()
        self.draw_minimap()
        self.draw_hearts()
        self.draw_suspicion()

    def draw_vision_cone(self):
        # cone de visão do alien: amarelo patrulhando, laranja procurando, vermelho perseguindo.
        # Cada raio para na primeira parede, então o cone não atravessa as paredes
        enemy = self.enemy
        origin = pygame.Vector2(enemy.rect.center)
        points = [origin]
        for k in range(-VIEW_ANGLE // 2, VIEW_ANGLE // 2 + 1, 4):
            direction = enemy.facing.rotate(k)
            length = self.map.ray_length(origin, direction, enemy.view_range())
            points.append(origin + direction * length)
        cam = pygame.Vector2(self.camera)
        points = [p - cam for p in points]
        if enemy.state == CHASE:
            color = (255, 40, 40)
        elif enemy.state == SEARCH:
            color = (255, 150, 30)
        else:
            color = (255, 230, 90)
        alpha = 70 if enemy.state == CHASE else 45
        self.cone_layer.fill((0, 0, 0, 0))
        pygame.draw.polygon(self.cone_layer, (*color, alpha), points)
        pygame.draw.lines(self.cone_layer, (*color, alpha + 60), False, points[1:], 1)
        self.screen.blit(self.cone_layer, (0, 0))

    def draw_ai_debug(self):
        # mostra o que o alien está verificando: raio de visão até você (com os pontos testados),
        # onde bateu na parede, o caminho que ele segue, o destino e os raios de audição/toque
        enemy = self.enemy
        cam = pygame.Vector2(self.camera)
        center = pygame.Vector2(enemy.rect.center) - cam

        # círculos: audição (só conta se você estiver correndo) e toque
        pygame.draw.circle(self.screen, (120, 200, 255) if enemy.heard else (70, 90, 120), center, HEAR_RANGE, 1)
        pygame.draw.circle(self.screen, (200, 120, 255), center, TOUCH_RANGE, 1)

        # caminho até o destino (blocos) e o destino
        for cell in enemy.path:
            p = pygame.Vector2(self.map.to_pixels(cell)) - cam
            pygame.draw.rect(self.screen, (0, 220, 220), (p.x - 2, p.y - 2, 4, 4))
        if enemy.waypoint is not None:  # ponto para onde ele está indo em linha reta
            wp = enemy.waypoint - cam
            pygame.draw.line(self.screen, (0, 255, 255), center, wp, 1)
            pygame.draw.circle(self.screen, (0, 255, 255), wp, 5, 2)
        if enemy.state == PATROL_STATE and enemy.patrol_goal is not None:
            goal = pygame.Vector2(self.map.to_pixels(enemy.patrol_goal)) - cam
            pygame.draw.rect(self.screen, (90, 160, 255), (goal.x - 6, goal.y - 6, 12, 12), 2)
        if enemy.last_seen is not None and enemy.state != PATROL_STATE:
            ls = pygame.Vector2(enemy.last_seen) - cam
            color = (255, 150, 30)
            pygame.draw.line(self.screen, color, ls + (-6, -6), ls + (6, 6), 2)
            pygame.draw.line(self.screen, color, ls + (-6, 6), ls + (6, -6), 2)

        # verificação de visão deste quadro
        check = enemy.check
        reason = '-'
        if check:
            reason = check['reason']
            start, end = check['from'] - cam, check['to'] - cam
            if check['samples']:
                last = (check['hit'] if check['hit'] is not None else check['to']) - cam
                pygame.draw.line(self.screen, (60, 255, 90) if check['result'] else (255, 70, 70), start, last, 1)
                for p in check['samples']:
                    pygame.draw.rect(self.screen, (255, 255, 255), (p.x - cam.x - 1, p.y - cam.y - 1, 2, 2))
                if check['hit'] is not None:  # onde a parede bloqueou
                    h = check['hit'] - cam
                    pygame.draw.circle(self.screen, (255, 40, 40), h, 5, 2)
            else:  # nem chegou a traçar o raio (longe ou fora do cone)
                self.draw_dashed(start, end, (150, 150, 150))

        # texto com o estado
        dist = pygame.Vector2(enemy.rect.center).distance_to(self.character.rect.center)
        angle = enemy.facing.angle_to(pygame.Vector2(self.character.rect.center) - pygame.Vector2(enemy.rect.center))
        angle = (angle + 180) % 360 - 180
        lines = [f'estado: {enemy.state}', f'visão: {reason}', f'suspeita: {enemy.suspicion * 100:.0f}%', f'dist: {dist:.0f}  ângulo: {angle:.0f}°']
        if enemy.state == SEARCH:
            lines.append(f'procurando: {max(0, enemy.search_timer):.1f}s  alcance: {enemy.view_range():.0f}')
        if enemy.heard:
            lines.append('ouviu você correndo')
        y = center.y + 22
        for text in lines:
            label = self.font_timer.render(text, True, (255, 255, 255))
            rect = label.get_rect(midtop=(center.x, y))
            pygame.draw.rect(self.screen, (0, 0, 0), rect.inflate(4, 0))
            self.screen.blit(label, rect)
            y += 11

    def draw_dashed(self, a, b, color, dash=6):
        a, b = pygame.Vector2(a), pygame.Vector2(b)
        length = a.distance_to(b)
        if length == 0:
            return
        direction = (b - a) / length
        for d in range(0, int(length), dash * 2):
            pygame.draw.line(self.screen, color, a + direction * d, a + direction * min(d + dash, length), 1)

    def draw_alert(self):
        # "!" quando te avista (pula) e "?" enquanto procura, em cima da cabeça do alien
        enemy = self.enemy
        top = self.to_screen(enemy.rect).midtop
        age = self.time - enemy.spotted_at
        if enemy.state == CHASE and age < 1.0:
            text, color = '!', (255, 60, 60)
            jump = round(-8 * max(0.0, 1 - age * 4))
        elif enemy.state == SEARCH:
            text, color = '?', (255, 170, 40)
            jump = round(math.sin(self.time * 6) * 2)
        elif enemy.suspicion > 0:
            # desconfiado: "?" que vai enchendo de baixo para cima conforme a suspeita sobe
            label = self.font_menu.render('?', True, (90, 90, 90))
            rect = label.get_rect(midbottom=(top[0], top[1] - 2))
            box = rect.inflate(6, 0)
            pygame.draw.rect(self.screen, self.config.black, box, border_radius=4)
            self.screen.blit(label, rect)
            fill = round(rect.height * enemy.suspicion)
            color = (255, int(220 - 160 * enemy.suspicion), 40)
            colored = self.font_menu.render('?', True, color)
            area = pygame.Rect(0, rect.height - fill, rect.width, fill)
            self.screen.blit(colored, (rect.x, rect.y + rect.height - fill), area)
            return
        else:
            return
        label = self.font_menu.render(text, True, color)
        rect = label.get_rect(midbottom=(top[0], top[1] - 2 + jump))
        pygame.draw.rect(self.screen, self.config.black, rect.inflate(6, 0), border_radius=4)
        self.screen.blit(label, rect)

    def draw_enemy(self):
        enemy = self.enemy
        rect = self.to_screen(enemy.rect)
        img = enemy.image
        if enemy.attack_time > 0:
            # bote: avança na direção do jogador e volta, crescendo um pouco
            t = 1 - enemy.attack_time / ATTACK_ANIM
            lunge = math.sin(t * math.pi)
            direction = pygame.Vector2(self.character.rect.center) - pygame.Vector2(enemy.rect.center)
            if direction.length():
                direction = direction.normalize()
            img = pygame.transform.rotozoom(img, 0, 1 + 0.25 * lunge)
            center = pygame.Vector2(rect.center) + direction * 12 * lunge
            self.screen.blit(img, img.get_rect(center=(round(center.x), round(center.y))))
            return
        if enemy.pause > 0:
            # atordoado depois do golpe: balança e estrelinhas girando em volta da cabeça
            wobble = round(math.sin(self.time * 20) * 1)
            self.screen.blit(img, rect.move(0, wobble))
            head = pygame.Vector2(rect.centerx, rect.top + 2)
            for k in range(3):
                a = self.time * 6 + k * 2.1
                p = head + pygame.Vector2(math.cos(a) * 13, math.sin(a) * 4)
                pygame.draw.rect(self.screen, (255, 230, 80), (round(p.x) - 1, round(p.y) - 1, 3, 3))
            # barrinha do atordoamento acabando
            w = round(24 * enemy.pause / ATTACK_PAUSE)
            pygame.draw.rect(self.screen, (0, 0, 0), (rect.centerx - 13, rect.bottom + 2, 26, 4))
            pygame.draw.rect(self.screen, (255, 230, 80), (rect.centerx - 12, rect.bottom + 3, w, 2))
            return
        else:
            wobble = round(math.sin(self.time * 12) * 2)
        self.screen.blit(img, rect.move(0, wobble))

    def draw_slash(self):
        # três riscos de garra sobre o jogador, que aparecem e somem
        age = self.time - self.hurt_time
        if self.slash_pos is None or age > SLASH_TIME:
            return
        t = age / SLASH_TIME
        cx, cy = self.to_screen(pygame.Rect(self.slash_pos, (0, 0))).topleft
        grow = min(1.0, t * 3)  # o risco "corre" no começo
        color = (255, int(255 * (1 - t)), int(255 * (1 - t)))
        width = max(1, round(4 * (1 - t)))
        for k in (-1, 0, 1):
            start = pygame.Vector2(cx - 14 + k * 7, cy - 16)
            end = start + pygame.Vector2(20, 30) * grow
            pygame.draw.line(self.screen, color, start, end, width)

    def draw_hearts(self):
        # 3 corações no canto superior esquerdo; o perdido treme e encolhe
        size = 3
        for i in range(MAX_LIVES):
            x, y = 8 + i * 26, 8
            full = i < self.lives
            lost_age = self.time - self.hurt_time
            just_lost = i == self.lives and lost_age < 0.6
            scale = 1.0
            if just_lost:
                x += round(math.sin(lost_age * 60) * 3 * (1 - lost_age / 0.6))
                scale = 1 + 0.5 * (1 - lost_age / 0.6)
            elif full and self.lives == 1:  # último coração bate
                scale = 1 + 0.12 * max(0.0, math.sin(self.time * 8))
            px = max(1, round(size * scale))
            ox = x - (px - size) * 3
            oy = y - (px - size) * 3
            for row, line in enumerate(HEART):
                for col, ch in enumerate(line):
                    if ch != 'X':
                        continue
                    rect = (ox + col * px, oy + row * px, px, px)
                    if full or just_lost:
                        color = (230, 40, 60) if (row, col) != (1, 1) else (255, 190, 200)
                        if just_lost:
                            color = (255, 255, 255) if int(lost_age * 20) % 2 else color
                    else:
                        color = (60, 30, 40)
                    self.screen.fill(color, rect)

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

    def inventory_panel(self):
        # painel no meio da parte de baixo da tela, qualquer que seja o tamanho dela
        sw, sh = self.screen.get_size()
        return pygame.Rect(sw // 2 - 74, sh - 62, 148, 58)

    def slot_center(self, i):
        panel = self.inventory_panel()
        return panel.centerx + (i - 1) * SLOT_GAP, panel.y + 36

    def draw_inventory(self):
        pt = self.language == 'PT-BR'
        panel = self.inventory_panel()
        # painel escuro com cantos arredondados e borda clara
        pygame.draw.rect(self.screen, (18, 18, 26), panel, border_radius=8)
        pygame.draw.rect(self.screen, (150, 150, 170), panel, 1, border_radius=8)
        count = sum(self.item_taken)
        complete = count == len(self.npcs)
        title = f'{"Itens" if pt else "Items"} {count}/{len(self.npcs)}'
        color = (255, 220, 80) if complete else (200, 200, 215)
        label = self.font_timer.render(title, True, color)
        self.screen.blit(label, label.get_rect(midtop=(panel.centerx, panel.y + 3)))

        for i, npc in enumerate(self.npcs):
            slot = pygame.Rect(0, 0, SLOT_SIZE, SLOT_SIZE)
            slot.center = self.slot_center(i)
            age = self.time - self.item_time[i] - FLY_TIME  # tempo desde que o item chegou no espaço
            arrived = self.item_taken[i] and age >= 0
            if arrived:
                # fundo dourado que brilha suave; mais forte logo que o item chega
                glow = 0.5 + 0.5 * math.sin(self.time * 3 + i)
                flash = max(0.0, 1 - age / 0.4)
                base = (60 + int(30 * glow + 80 * flash), 48 + int(20 * glow + 70 * flash), 20)
                pygame.draw.rect(self.screen, base, slot, border_radius=6)
                pygame.draw.rect(self.screen, (255, 210, 90), slot, 2, border_radius=6)
                # pulinho ao chegar: cresce e volta ao tamanho normal
                scale = 1 + 0.45 * math.exp(-age * 8) * math.cos(age * 20)
                img = npc.image_item if abs(scale - 1) < 0.01 else pygame.transform.rotozoom(npc.image_item, 0, scale)
                self.screen.blit(img, img.get_rect(center=slot.center))
            else:
                pygame.draw.rect(self.screen, (34, 34, 46), slot, border_radius=6)
                pygame.draw.rect(self.screen, (80, 80, 100), slot, 1, border_radius=6)
                self.screen.blit(self.silhouettes[i], self.silhouettes[i].get_rect(center=slot.center))

        if complete:  # todos os itens: o painel ganha uma borda dourada pulsando
            pulse = int(2 + math.sin(self.time * 6) * 1.5)
            pygame.draw.rect(self.screen, (255, 210, 90), panel.inflate(pulse * 2, pulse * 2), 2, border_radius=10)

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

    def draw_level_select(self):
        pt = self.language == 'PT-BR'
        lang = 'PT-BR' if pt else 'EN-US'
        sw, sh = self.screen.get_size()
        self.screen.fill((255, 255, 255))
        black = self.config.black
        title = self.font_menu.render('Escolha a fase' if pt else 'Choose a level', True, black)
        self.screen.blit(title, title.get_rect(center=(sw // 2, 90)))

        card_w, card_h, gap = 150, 170, 12
        left = (sw - (card_w * len(LEVELS) + gap * (len(LEVELS) - 1))) // 2
        for i, level in enumerate(LEVELS):
            card = pygame.Rect(left + i * (card_w + gap), 160, card_w, card_h)
            selected = i == self.level
            if selected:  # a fase escolhida sobe um pouco e balança
                card.y -= 6 + round(2 * math.sin(self.time * 5))
            pygame.draw.rect(self.screen, (240, 240, 245) if selected else (255, 255, 255), card)
            pygame.draw.rect(self.screen, black, card, 3 if selected else 1)
            # prévia do mapa da fase
            preview = pygame.transform.smoothscale(self.maps[i].minimap, (card_w - 14, (card_w - 14) * 3 // 4))
            self.screen.blit(preview, preview.get_rect(midtop=(card.centerx, card.y + 7)))
            name = self.font_menu_small.render(f'{i + 1}. {level["name"][lang]}', True, black)
            self.screen.blit(name, name.get_rect(center=(card.centerx, card.y + 125)))
            best = self.best_times.get(i)
            info = (('Recorde: ' if pt else 'Best: ') + self.format_time(best)) if best is not None else '--:--'
            label = self.font.render(info, True, (90, 90, 90))
            self.screen.blit(label, label.get_rect(center=(card.centerx, card.y + 150)))

        hint = ('Setas ou 1-3 escolhem  ·  Espaço joga  ·  Esc volta' if pt
                else 'Arrows or 1-3 to choose  ·  Space to play  ·  Esc to go back')
        if self.leaderboard.enabled:
            hint += '  ·  R ranking'
        label = self.font.render(hint, True, black)
        self.screen.blit(label, label.get_rect(center=(sw // 2, 390)))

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
        best = self.best_times.get(self.level)
        if best is not None:
            lines.append(('Melhor tempo: ' if pt else 'Best time: ') + self.format_time(best))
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
        if self.leaderboard.enabled and not self.submitted:
            tip = self.font.render('Enter salva seu tempo no ranking online' if pt
                                   else 'Enter saves your time to the online ranking', True, (255, 220, 80))
            self.screen.blit(tip, tip.get_rect(center=(cx, 345)))
        hint = self.font.render('Espaço joga de novo  ·  Esc escolhe outra fase' if pt
                                else 'Space to play again  ·  Esc to choose another level', True, self.config.white)
        rect = hint.get_rect(center=(cx, 380))
        self.screen.blit(hint, rect)
        pygame.draw.rect(self.screen, self.config.white, rect.inflate(10, 6), 1)

    # ---------- ranking online ----------

    def open_ranking(self):
        self.sound.play('select')
        self.leaderboard.load(self.level)
        self.state = RANKING

    def draw_name_entry(self):
        pt = self.language == 'PT-BR'
        self.screen.fill((15, 20, 45))
        cx = self.screen.get_width() // 2
        title = self.font_menu.render('Seu nome' if pt else 'Your name', True, (255, 220, 80))
        self.screen.blit(title, title.get_rect(center=(cx, 170)))
        cursor = '_' if int(self.time * 2) % 2 else ' '
        box = pygame.Rect(0, 0, 220, 36)
        box.center = (cx, 230)
        pygame.draw.rect(self.screen, self.config.white, box, 2)
        name = self.font_menu.render(self.player_name + cursor, True, self.config.white)
        self.screen.blit(name, name.get_rect(center=box.center))
        info = self.font.render(('Tempo: ' if pt else 'Time: ') + self.format_time(self.elapsed), True, self.config.white)
        self.screen.blit(info, info.get_rect(center=(cx, 280)))
        hint = self.font.render('Enter envia  ·  Esc cancela' if pt else 'Enter to send  ·  Esc to cancel',
                                True, self.config.white)
        self.screen.blit(hint, hint.get_rect(center=(cx, 380)))

    def draw_ranking(self):
        pt = self.language == 'PT-BR'
        lb = self.leaderboard
        self.screen.fill((15, 20, 45))
        cx = self.screen.get_width() // 2
        name = LEVELS[self.level]['name']['PT-BR' if pt else 'EN-US']
        title = self.font_menu.render('Ranking - ' + name, True, (255, 220, 80))
        self.screen.blit(title, title.get_rect(center=(cx, 70)))
        status = lb.status.get(self.level)
        msg = None
        if lb.sending:
            msg = 'Enviando...' if pt else 'Sending...'
        elif status == 'loading' and self.level not in lb.entries:
            msg = 'Carregando...' if pt else 'Loading...'
        elif status == 'error':
            msg = 'Sem conexão com o ranking' if pt else 'Could not reach the ranking'
        elif not lb.entries.get(self.level):
            msg = 'Ninguém venceu esta fase ainda' if pt else 'Nobody has won this level yet'
        if msg:
            label = self.font_menu_small.render(msg, True, self.config.white)
            self.screen.blit(label, label.get_rect(center=(cx, 220)))
        else:
            for k, row in enumerate(lb.entries[self.level]):
                mine = self.submitted and row['name'] == self.player_name and \
                    abs(row['time_seconds'] - self.elapsed) < 0.02
                color = (120, 255, 120) if mine else self.config.white
                y = 115 + k * 24
                for text, x, anchor in ((f'{k + 1}.', cx - 130, 'midright'),
                                        (row['name'], cx - 115, 'midleft'),
                                        (self.format_time(row['time_seconds']), cx + 130, 'midright')):
                    label = self.font_menu_small.render(text, True, color)
                    self.screen.blit(label, label.get_rect(**{anchor: (x, y)}))
        if lb.sent_ok is False and self.submitted:
            err = self.font.render('Não foi possível enviar seu tempo' if pt else 'Could not send your time',
                                   True, (255, 120, 120))
            self.screen.blit(err, err.get_rect(center=(cx, 360)))
        hint = self.font.render('Espaço joga esta fase  ·  Esc volta' if pt else 'Space to play  ·  Esc to go back',
                                True, self.config.white)
        self.screen.blit(hint, hint.get_rect(center=(cx, 390)))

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
