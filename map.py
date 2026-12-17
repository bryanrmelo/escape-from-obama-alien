import math
import random
from collections import deque
import pygame

TILE = 32  # tamanho de cada bloco do mapa em pixels
WIDTH, HEIGHT = 64, 48  # tamanho do mapa em blocos (2048x1536 px)

# Tilelist1.png é uma grade de blocos de 128x128 px separados por 2 px
TILESET = 'map/Tilelists/Tilelist1.png'
BLOCK, STEP, OFFSET = 128, 130, 2
INNER_MARGIN = 16
INNER = BLOCK - 2 * INNER_MARGIN  # 96: múltiplo de TILE
FLOORS = {  # tipo de chão -> (coluna, linha) do bloco no tileset
    'madeira': (1, 0),
    'madeira_escura': (0, 0),
    'escuro': (2, 2),
    'metal': (1, 5),
    'grade': (1, 4),
}
CORRIDOR_WIDTH = 3
MINIMAP_SCALE = 2  # pixels por bloco no minimapa


# ---------- formas das salas: cada função devolve o conjunto de blocos (x, y) da sala ----------

def rect_shape(cx, cy, w, h):
    return {(x, y) for x in range(cx - w // 2, cx + (w + 1) // 2) for y in range(cy - h // 2, cy + (h + 1) // 2)}


def ellipse_shape(cx, cy, rx, ry):
    return {(x, y) for x in range(cx - rx, cx + rx + 1) for y in range(cy - ry, cy + ry + 1)
            if ((x - cx) / (rx + 0.5)) ** 2 + ((y - cy) / (ry + 0.5)) ** 2 <= 1}


def l_shape(cx, cy, w, h, corner):
    # retângulo sem um dos quatro cantos
    cells = rect_shape(cx, cy, w, h)
    cut_x = (lambda x: x >= cx) if corner in ('ne', 'se') else (lambda x: x < cx)
    cut_y = (lambda y: y < cy) if corner in ('ne', 'nw') else (lambda y: y >= cy)
    return {(x, y) for (x, y) in cells if not (cut_x(x) and cut_y(y))}


def cross_shape(cx, cy, arm, thick):
    return rect_shape(cx, cy, arm * 2 + 1, thick) | rect_shape(cx, cy, thick, arm * 2 + 1)


def diamond_shape(cx, cy, r):
    return {(x, y) for x in range(cx - r, cx + r + 1) for y in range(cy - r, cy + r + 1)
            if abs(x - cx) + abs(y - cy) <= r}


def t_shape(cx, cy, w, thick, stem):
    bar = rect_shape(cx, cy - stem // 2, w, thick)
    return bar | rect_shape(cx, cy + 1, thick, stem)


def pillars(cx, cy):
    # 4 blocos no meio da sala que viram colunas
    return {(cx - 2, cy - 1), (cx + 2, cy - 1), (cx - 2, cy + 1), (cx + 2, cy + 1)}


class Room:
    def __init__(self, name, cells, center, floor):
        self.name = name
        self.cells = cells
        self.center = center
        self.floor = floor


def make_shape(shape, center):
    # transforma a descrição da fase (levels.py) no conjunto de blocos da sala
    kind, *args = shape
    cx, cy = center
    if kind == 'rect':
        return rect_shape(cx, cy, *args)
    if kind == 'ellipse':
        return ellipse_shape(cx, cy, *args)
    if kind == 'l':
        return l_shape(cx, cy, *args)
    if kind == 'cross':
        return cross_shape(cx, cy, *args)
    if kind == 'diamond':
        return diamond_shape(cx, cy, *args)
    if kind == 't':
        return t_shape(cx, cy, *args)
    if kind == 'pillars':
        return rect_shape(cx, cy, *args) - pillars(cx, cy)
    raise ValueError(f'forma desconhecida: {kind}')


class Map:
    def __init__(self, config, level):
        self.floor = {}  # bloco (x, y) -> tipo de chão; o que não está aqui é parede/vazio

        # Salão Oval e as 10 salas da fase
        ox, oy = level['oval']
        self.oval = Room('Salão Oval', ellipse_shape(ox, oy, 9, 5), (ox, oy), 'tapete')
        self.rooms = [Room(name, make_shape(shape, center), center, floor)
                      for name, shape, center, floor in level['rooms']]
        for room in [self.oval] + self.rooms:
            for cell in room.cells:
                self.floor[cell] = room.floor

        for a, b in level['links']:
            end = self.oval.center if b == 'oval' else self.rooms[b].center
            self.carve_corridor(self.rooms[a].center, end)
        # os corredores não podem apagar as colunas
        for _, shape, center, _ in level['rooms']:
            if shape[0] == 'pillars':
                for cell in pillars(*center):
                    self.floor.pop(cell, None)

        # onde o jogador começa e onde o chefe aparece, relativo ao Salão Oval
        self.start = (ox, oy + 3)
        self.boss_spot = (ox, oy - 1)

        self.surface = self.render()
        self.minimap = self.render_minimap()

    def carve_corridor(self, start, end):
        # corredor em "L": primeiro na horizontal, depois na vertical
        (x1, y1), (x2, y2) = start, end
        half = CORRIDOR_WIDTH // 2
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for dy in range(-half, half + 1):
                self.floor.setdefault((x, y1 + dy), 'escuro')
        for y in range(min(y1, y2), max(y1, y2) + 1):
            for dx in range(-half, half + 1):
                self.floor.setdefault((x2 + dx, y), 'escuro')

    # ---------- desenho (feito uma vez só numa superfície grande) ----------

    def render(self):
        sheet = pygame.image.load(TILESET).convert_alpha()
        # cada bloco de 128 px tem uma moldura escura desenhada nas bordas; usa só o miolo
        # (96 px, sem 16 px de cada lado), que repete sem emenda a cada 3 blocos do mapa
        blocks = {name: sheet.subsurface((OFFSET + c * STEP + INNER_MARGIN, OFFSET + r * STEP + INNER_MARGIN,
                                          INNER, INNER))
                  for name, (c, r) in FLOORS.items()}

        surface = pygame.Surface((WIDTH * TILE, HEIGHT * TILE)).convert()
        surface.fill((10, 10, 14))
        for (x, y), kind in self.floor.items():
            rect = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
            if kind == 'tapete':
                surface.fill((28, 44, 92), rect)
            else:
                # recorta o pedaço do miolo que corresponde a esta posição, para o padrão continuar
                piece = ((x * TILE) % INNER, (y * TILE) % INNER, TILE, TILE)
                surface.blit(blocks[kind], rect, piece)

        # paredes: blocos vazios encostados em algum chão
        for x in range(WIDTH):
            for y in range(HEIGHT):
                if (x, y) in self.floor:
                    continue
                if any((x + dx, y + dy) in self.floor for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                    rect = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
                    surface.fill((92, 88, 84), rect)
                    surface.fill((128, 122, 114), rect.inflate(0, -TILE + 6).move(0, -TILE // 2 + 3))
                    pygame.draw.rect(surface, (50, 46, 44), rect, 1)

        self.draw_oval_office(surface)
        # garante alfa 255 em todo o mapa. No macOS a tela tem canal alfa; com alfa 0 no chão,
        # os sprites desenhados por cima ficavam com uma caixa preta em volta
        surface.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MAX)
        return surface

    def draw_oval_office(self, surface):
        cx, cy = self.to_pixels(self.oval.center)
        rx, ry = 9 * TILE, 5 * TILE
        # borda dourada do tapete
        pygame.draw.ellipse(surface, (196, 160, 70), (cx - rx + 8, cy - ry + 8, rx * 2 - 16, ry * 2 - 16), 4)
        # selo no centro
        pygame.draw.circle(surface, (210, 180, 90), (cx, cy + 20), 46)
        pygame.draw.circle(surface, (28, 44, 92), (cx, cy + 20), 40)
        pygame.draw.circle(surface, (210, 180, 90), (cx, cy + 20), 30, 3)
        for i in range(13):  # estrelinhas em volta do selo
            a = i / 13 * 2 * math.pi
            pygame.draw.circle(surface, (240, 230, 200), (cx + int(36 * math.cos(a)), cy + 20 + int(36 * math.sin(a))), 2)
        # mesa presidencial e bandeiras atrás dela
        desk = pygame.Rect(0, 0, 120, 40)
        desk.center = (cx, cy - 2 * TILE - 8)
        pygame.draw.rect(surface, (92, 56, 30), desk)
        pygame.draw.rect(surface, (60, 36, 20), desk, 3)
        for fx, color in ((cx - 90, (180, 30, 40)), (cx + 90, (40, 60, 150))):
            pygame.draw.line(surface, (200, 200, 200), (fx, cy - 4 * TILE), (fx, cy - 2 * TILE), 3)
            pygame.draw.rect(surface, color, (fx + 2, cy - 4 * TILE, 22, 14))

    def render_minimap(self, scale=MINIMAP_SCALE):
        # mapa pequeno: salas em cinza claro, corredores mais escuros, Salão Oval em azul
        room_cells = set()
        for room in self.rooms:
            room_cells |= room.cells
        # fundo opaco: assim a vinheta vermelha da tela não aparece por baixo do minimapa
        surface = pygame.Surface((WIDTH * scale, HEIGHT * scale))
        surface.fill((12, 12, 16))
        for (x, y), kind in self.floor.items():
            if (x, y) in self.oval.cells:
                color = (60, 90, 180)
            elif (x, y) in room_cells:
                color = (150, 150, 160)
            else:
                color = (85, 85, 95)
            surface.fill(color, (x * scale, y * scale, scale, scale))
        pygame.draw.rect(surface, (255, 255, 255), surface.get_rect(), 1)
        return surface

    def draw(self, screen, camera):
        screen.blit(self.surface, (0, 0), pygame.Rect(camera, screen.get_size()))

    # ---------- utilidades ----------

    @staticmethod
    def to_pixels(cell):
        return cell[0] * TILE + TILE // 2, cell[1] * TILE + TILE // 2

    def pixel_size(self):
        return WIDTH * TILE, HEIGHT * TILE

    def blocked(self, rect):
        # True se o retângulo encosta em algum bloco que não é chão
        for x in range(rect.left // TILE, (rect.right - 1) // TILE + 1):
            for y in range(rect.top // TILE, (rect.bottom - 1) // TILE + 1):
                if (x, y) not in self.floor:
                    return True
        return False

    def line_of_sight(self, a, b, step=8):
        # True se não há parede entre os pontos a e b (em pixels)
        return self.trace(a, b, step)[0]

    def trace(self, a, b, step=8):
        # anda de a até b testando um ponto a cada `step` px.
        # Devolve (livre?, pontos testados, ponto onde bateu na parede ou None)
        a, b = pygame.Vector2(a), pygame.Vector2(b)
        dist = a.distance_to(b)
        samples = []
        if dist == 0:
            return True, samples, None
        direction = (b - a) / dist
        travelled = 0.0
        while travelled < dist:
            p = a + direction * travelled
            samples.append(p)
            if (int(p.x) // TILE, int(p.y) // TILE) not in self.floor:
                return False, samples, p
            travelled += step
        return True, samples, None

    def ray_length(self, origin, direction, max_length, step=6):
        # até onde um raio anda a partir de origin antes de bater numa parede
        travelled = 0.0
        while travelled < max_length:
            p = origin + direction * travelled
            if (int(p.x) // TILE, int(p.y) // TILE) not in self.floor:
                return travelled
            travelled += step
        return max_length

    @staticmethod
    def to_cell(position):
        return position[0] // TILE, position[1] // TILE

    def find_path(self, start, goal):
        # BFS: espalha uma "onda" a partir do início, bloco a bloco, só por chão.
        # Como todo passo custa igual, o primeiro caminho que chega no objetivo é o mais curto.
        came_from = {start: None}  # bloco -> de qual bloco a onda veio
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell == goal:
                break
            x, y = cell
            for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if neighbor in self.floor and neighbor not in came_from:
                    came_from[neighbor] = cell
                    queue.append(neighbor)
        if goal not in came_from:
            return []  # sem caminho
        # volta do objetivo até o início seguindo o "de onde veio"
        path = []
        cell = goal
        while cell is not None:
            path.append(cell)
            cell = came_from[cell]
        path.reverse()
        return path

    def interior_cells(self, room):
        # blocos da sala que não encostam em parede (bons para colocar NPCs e itens)
        return [(x, y) for (x, y) in room.cells
                if all((x + dx, y + dy) in self.floor for dx in (-1, 0, 1) for dy in (-1, 0, 1))]

    def random_spot(self, room, avoid=None, min_distance=0):
        cells = self.interior_cells(room)
        if avoid is not None:
            far = [c for c in cells if abs(c[0] - avoid[0]) + abs(c[1] - avoid[1]) >= min_distance]
            cells = far or cells
        return random.choice(cells)
