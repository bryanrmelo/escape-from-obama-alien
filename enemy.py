import random
import pygame
from map import TILE
from alien_sprite import make_frames

ENEMY_SPEED = 2.65  # pixels por quadro (perseguindo)
PATROL_FACTOR = 0.75  # patrulhando anda um pouco mais devagar
SEARCH_FACTOR = 0.9  # procurando
ATTACK_PAUSE = 2.2  # segundos atordoado (parado) depois de atacar: tempo para você fugir
ATTACK_ANIM = 0.35  # duração da pose de ataque
REPATH_TIME = 0.4  # de quanto em quanto tempo (s) recalcula o caminho
LOOKAHEAD = 12  # quantos pontos do caminho à frente ele tenta alcançar em linha reta
BODY_RADIUS = 15  # meia largura do corpo, para não cortar quina de parede

# cone de visão
VIEW_RANGE = 260  # alcance em pixels
VIEW_ANGLE = 80  # abertura total em graus
ALERT_RANGE = 420  # alcance logo depois de perder você de vista (alerta); volta ao normal durante a busca
HEAR_RANGE = 150  # ouve o jogador correndo dentro dessa distância
TOUCH_RANGE = 40  # muito perto: percebe mesmo sem ver
SEARCH_TIME = 4.0  # segundos procurando depois de te perder (ou de ouvir você)
# suspeita: com você por perto e sem parede no meio, ele para, se vira para você e a suspeita sobe.
# Cheia (1.0) = te achou e começa a perseguir
SUSPECT_RANGE = 220  # distância em que ele começa a desconfiar mesmo sem te ver no cone
SUSPECT_SEE_RATE = 2.2  # por segundo, com você dentro do cone (enche em ~0,5 s)
SUSPECT_NEAR_RATE = 0.45  # por segundo, perto mas fora do cone (mais rápido quanto mais perto)
SUSPECT_DECAY = 0.35  # por segundo, quando não há nada suspeito
TURN_SPEED = 120  # graus por segundo que ele gira na sua direção quando desconfia
SPOT_COOLDOWN = 3.0  # não repete o "!" e o som se te viu há menos que isso
LOSE_SIGHT_GRACE = 2.0  # depois de te perder de vista, ainda segue onde você está por esse tempo

PATROL, CHASE, SEARCH = 'patrol', 'chase', 'search'
DIRECTION_VECTORS = {1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1)}


class Enemy:
    def __init__(self):
        self.frames, self.attack_image = make_frames()
        self.direction = 3
        self.walk_time = 0
        self.image = self.frames[3][0]
        self.rect = self.image.get_rect()
        self.velocity = ENEMY_SPEED
        self.pos = pygame.Vector2(self.rect.center)  # posição com casas decimais (o rect só guarda inteiros)
        self.reset_ai()

    def reset_ai(self):
        self.path = []  # lista de blocos (x, y) até o destino
        self.goal_cell = None  # bloco do destino quando o caminho foi calculado
        self.waypoint = None  # ponto para onde está indo agora (aparece no debug)
        self.repath_timer = 0
        self.pause = 0  # tempo que ainda fica parado depois de atacar
        self.attack_time = 0  # tempo restante da pose de ataque
        self.state = PATROL
        self.facing = pygame.Vector2(0, 1)  # para onde o cone aponta
        self.last_seen = None  # último lugar (pixels) onde viu ou ouviu o jogador
        self.search_timer = 0
        self.look_time = 0  # tempo olhando em volta no ponto da busca
        self.unseen_time = 0
        self.patrol_goal = None
        self.spotted_at = -10  # quando avistou o jogador (para o "!")
        self.seen_time = -10  # última vez que te viu
        self.suspicion = 0.0  # 0 a 1
        self.suspicious = False  # desconfiando neste quadro (parado, virando para você)
        self.suspect_started = False  # o jogo toca o som e zera
        self.just_spotted = False  # o jogo toca o som e zera
        self.check = None  # última verificação de visão (para mostrar na tela)
        self.heard = False  # ouviu você correndo neste quadro
        self.alert = False  # busca começou por ter te perdido de vista (cone mais longo)

    def place(self, center):
        self.rect.center = center
        self.pos = pygame.Vector2(center)
        self.reset_ai()

    def attack(self):
        self.pause = ATTACK_PAUSE
        self.attack_time = ATTACK_ANIM

    def can_attack(self):
        return self.pause <= 0

    # ---------- visão ----------

    def sees(self, point, game_map):
        # verifica em 3 passos (distância, ângulo, paredes) e guarda em self.check como foi,
        # para o jogo poder mostrar na tela
        to_point = pygame.Vector2(point) - self.pos
        dist = to_point.length()
        check = {'from': pygame.Vector2(self.pos), 'to': pygame.Vector2(point), 'samples': [], 'hit': None}
        self.check = check
        if dist > self.view_range():
            check['result'], check['reason'] = False, 'longe'
            return False
        if dist > TOUCH_RANGE and not self.in_cone(to_point):
            check['result'], check['reason'] = False, 'fora do cone'
            return False
        clear, check['samples'], check['hit'] = game_map.trace(self.pos, point)
        check['result'] = clear
        check['reason'] = ('perto demais' if dist <= TOUCH_RANGE else 'viu') if clear else 'parede'
        return clear

    def view_range(self):
        # ao sair da perseguição o alien fica em alerta: enxerga bem mais longe para a frente,
        # e o alcance vai voltando ao normal até o fim da busca
        if self.state == SEARCH and self.alert:
            t = max(0.0, self.search_timer) / SEARCH_TIME
            return VIEW_RANGE + (ALERT_RANGE - VIEW_RANGE) * t
        return VIEW_RANGE

    def in_cone(self, vector):
        angle = (self.facing.angle_to(vector) + 180) % 360 - 180  # entre -180 e 180
        return abs(angle) <= VIEW_ANGLE / 2

    # ---------- atualização ----------

    def update_image(self, dt):
        self.attack_time = max(0, self.attack_time - dt)
        if self.attack_time > 0:
            self.image = self.attack_image
        elif self.pause > 0:
            self.image = self.frames[self.direction][0]  # parado
        else:
            self.walk_time += dt
            self.image = self.frames[self.direction][int(self.walk_time * 6) % 2]

    def update(self, character, game_map, dt, time):
        self.update_image(dt)
        if self.pause > 0:  # depois de atacar fica parado
            self.pause -= dt
            return
        self.think(character, game_map, dt, time)
        if self.suspicious and self.state != CHASE:
            return  # para e fica olhando na sua direção

        if self.state == CHASE:
            goal_point = pygame.Vector2(character.rect.center)
            speed = self.velocity
        elif self.state == SEARCH:
            if self.last_seen is None:  # segurança: sem pista, procura onde você está agora
                self.last_seen = character.rect.center
            goal_point = pygame.Vector2(self.last_seen)
            speed = self.velocity * SEARCH_FACTOR
        else:
            goal_point = pygame.Vector2(game_map.to_pixels(self.patrol_goal))
            speed = self.velocity * PATROL_FACTOR
        self.follow(goal_point, game_map, dt, speed)

        # chegou no lugar onde te viu: olha em volta um pouco e vasculha outro ponto da sala por perto
        if self.state == SEARCH and self.pos.distance_to(goal_point) < 6:
            self.facing.rotate_ip(140 * dt)
            self.direction = self.direction_from(self.facing)
            self.look_time += dt
            if self.look_time > 1.2:
                self.look_time = 0
                self.last_seen = game_map.to_pixels(self.spot_near(game_map, self.last_seen))
        else:
            self.look_time = 0
        # chegou no fim da patrulha: escolhe outra sala
        if self.state == PATROL and self.pos.distance_to(goal_point) < 6:
            self.patrol_goal = None

    def think(self, character, game_map, dt, time):
        player = character.rect.center
        to_player = pygame.Vector2(player) - self.pos
        dist = to_player.length()
        seen = self.sees(player, game_map)
        heard = character.moving and character.running() and dist < HEAR_RANGE
        self.heard = heard
        # perto e sem parede no meio, mesmo fora do cone
        near = dist <= SUSPECT_RANGE and (seen or game_map.line_of_sight(self.pos, player))
        self.suspicious = False

        if self.state == SEARCH and self.alert and (seen or near):
            # acabou de te perder: não para para desconfiar, te reconhece na hora
            self.start_chase(player, time)
            return

        if self.state != CHASE:
            # sobe a suspeita: rápido se te vê no cone, devagar se só está perto (mais rápido correndo)
            if seen:
                rate = SUSPECT_SEE_RATE
            elif near:
                rate = SUSPECT_NEAR_RATE * (0.4 + (1 - dist / SUSPECT_RANGE)) * (2 if heard else 1)
            else:
                rate = 0
            if rate:
                if self.suspicion == 0:
                    self.suspect_started = True
                self.suspicion = min(1.0, self.suspicion + rate * dt)
                self.suspicious = True
                self.last_seen = player
                self.turn_towards(to_player, dt)
            else:
                self.suspicion = max(0.0, self.suspicion - SUSPECT_DECAY * dt)
            if self.suspicion >= 1:
                self.start_chase(player, time)
                return

        if self.state == CHASE and seen:
            self.seen_time = time
            self.last_seen = player
            self.unseen_time = 0
        elif self.state == CHASE:
            # perdeu de vista: segue um pouquinho e depois vai procurar
            self.unseen_time += dt
            if self.unseen_time < LOSE_SIGHT_GRACE:
                self.last_seen = player
            else:
                self.state = SEARCH
                self.search_timer = SEARCH_TIME
                self.alert = True
                self.suspicion = 0.0
        elif heard and not self.suspicious:
            # ouviu passos de corrida (longe, sem linha de visão): vai ver o que foi
            if self.state != SEARCH:
                self.alert = False
            self.state = SEARCH
            self.last_seen = player
            self.search_timer = SEARCH_TIME
        elif self.state == SEARCH:
            self.search_timer -= dt
            if self.search_timer <= 0:
                self.state = PATROL
                # a patrulha começa pela sala onde ele te viu por último
                self.patrol_goal = self.spot_near(game_map, self.last_seen)

        if self.state == PATROL and self.patrol_goal is None:
            room = random.choice(game_map.rooms)
            self.patrol_goal = game_map.random_spot(room)

    def start_chase(self, player, time):
        # só avisa ("!" + som) se fazia um tempo que não te via: entrar e sair da visão
        # rápido não fica repetindo o aviso
        if time - self.seen_time > SPOT_COOLDOWN:
            self.just_spotted = True
            self.spotted_at = time
        self.seen_time = time
        self.state = CHASE
        self.last_seen = player
        self.unseen_time = 0
        self.suspicion = 1.0

    def turn_towards(self, vector, dt):
        # gira o olhar aos poucos (no máximo TURN_SPEED graus por segundo)
        if vector.length() == 0:
            return
        angle = (self.facing.angle_to(vector) + 180) % 360 - 180
        step = max(-TURN_SPEED * dt, min(TURN_SPEED * dt, angle))
        self.facing.rotate_ip(step)
        self.direction = self.direction_from(self.facing)

    @staticmethod
    def spot_near(game_map, point):
        if point is None:
            return None
        px, py = point
        room = min(game_map.rooms, key=lambda r: (game_map.to_pixels(r.center)[0] - px) ** 2
                   + (game_map.to_pixels(r.center)[1] - py) ** 2)
        return game_map.random_spot(room)

    def follow(self, goal_point, game_map, dt, speed):
        goal_cell = game_map.to_cell(goal_point)
        self.repath_timer -= dt
        if goal_cell != self.goal_cell or self.repath_timer <= 0:
            self.path = game_map.find_path(game_map.to_cell(self.pos), goal_cell)
            self.goal_cell = goal_cell
            self.repath_timer = REPATH_TIME

        # pontos de passagem: centros dos blocos do caminho e, no fim, o destino exato.
        # Em vez de ir bloco a bloco (o que fazia ele voltar ao centro do bloco atual a cada
        # recálculo), mira no ponto MAIS DISTANTE que dá para alcançar em linha reta sem
        # o corpo encostar em parede. Na prática os "nós" viram trechos retos grandes.
        waypoints = [pygame.Vector2(game_map.to_pixels(c)) for c in self.path[1:]] + [pygame.Vector2(goal_point)]
        best = 0
        for k, point in enumerate(waypoints[:LOOKAHEAD]):
            if not self.body_fits(game_map, self.pos, point):
                break
            best = k
        target = waypoints[best]
        # descarta os blocos que ficaram para trás
        if best:
            del self.path[:min(best, len(self.path) - 1)]
        self.waypoint = target
        self.move_towards(target, speed)

    def body_fits(self, game_map, a, b):
        # linha reta de a até b, testada no centro e nas duas laterais do corpo
        direction = pygame.Vector2(b) - pygame.Vector2(a)
        if direction.length() == 0:
            return True
        side = direction.normalize().rotate(90) * BODY_RADIUS
        return all(game_map.line_of_sight(pygame.Vector2(a) + o, pygame.Vector2(b) + o, step=6)
                   for o in (pygame.Vector2(), side, -side))

    def move_towards(self, target, speed):
        delta = target - self.pos
        if delta.length() == 0:
            return
        step = delta if delta.length() <= speed else delta.normalize() * speed
        self.pos += step
        self.rect.center = (round(self.pos.x), round(self.pos.y))
        # o cone vira aos poucos para onde ele anda
        self.facing = self.facing.lerp(step.normalize(), 0.2)
        if self.facing.length() == 0:
            self.facing = step.normalize()
        self.facing.normalize_ip()
        self.direction = self.direction_from(step)

    @staticmethod
    def direction_from(vector):
        if abs(vector.x) >= abs(vector.y):
            return 1 if vector.x > 0 else 2
        return 3 if vector.y > 0 else 4

