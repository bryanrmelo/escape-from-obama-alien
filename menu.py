import pygame
import time

class Menu:
    def __init__(self, screen):
        self.screen = screen  # usa a tela criada pelo Game em vez de criar outra
        self.white_cyan = False
        self.cyan_blue = False
        self.blue_pink = False
        self.pink_red = False
        self.red_yellow = False
        self.yellow_green = False
        self.r = 255
        self.g = 255
        self.b = 255

    # textos do menu principal por idioma (o de cima é o título)
    MAIN_MENU = {
        'PT-BR': ['Escape from Obama`s Alien', 'Jogar (Espaço)', 'Sobre (A)', 'Opções (O)', 'Sair do jogo (Q)'],
        'EN-US': ['Escape from Obama`s Alien', 'Play (Space)', 'About (A)', 'Options (O)', 'Quit game (Q)'],
    }

    def draw(self, font, black, language):
        # layout calculado: título e botões centralizados, botões da mesma largura e altura,
        # com o mesmo espaço entre eles e o texto centralizado dentro de cada caixa
        title, *items = self.MAIN_MENU.get(language, self.MAIN_MENU['PT-BR'])
        self.screen.fill((255, 255, 255))
        cx = self.screen.get_width() // 2

        label = font.render(title, True, black)
        box = label.get_rect(center=(cx, 130)).inflate(40, 24)
        pygame.draw.rect(self.screen, black, box, 2)
        self.screen.blit(label, label.get_rect(center=box.center))

        labels = [font.render(text, True, black) for text in items]
        width = max(l.get_width() for l in labels) + 48
        height, gap = 38, 12
        top = 220
        for k, label in enumerate(labels):
            button = pygame.Rect(0, 0, width, height)
            button.midtop = (cx, top + k * (height + gap))
            pygame.draw.rect(self.screen, black, button, 1)
            self.screen.blit(label, label.get_rect(center=button.center))

    # telas "Sobre" e "Opções": título, linhas de informação e botão de voltar
    ABOUT = {
        'PT-BR': ('Sobre', [('Créditos', 'Bryan e Marcella'), ('Data', '17/12/26'), ('Versão', '0.02')], 'Voltar (V)'),
        'EN-US': ('About', [('Credits', 'Bryan and Marcella'), ('Date', '12/17/26'), ('Version', '0.02')], 'Back (B)'),
    }
    OPTIONS = {
        'PT-BR': ('Opções', [('Idioma', 'PT-BR'), ('Resolução', 'do monitor'), ('Tela cheia', 'F11')], 'Voltar (V)'),
        'EN-US': ('Options', [('Language', 'EN-US'), ('Resolution', 'monitor'), ('Fullscreen', 'F11')], 'Back (B)'),
    }

    def draw_about(self, font, font_menu_small, black, language):
        self.draw_info_page(self.ABOUT.get(language, self.ABOUT['PT-BR']), font, font_menu_small, black)

    def draw_options(self, font, font_menu_small, black, language):
        self.draw_info_page(self.OPTIONS.get(language, self.OPTIONS['PT-BR']), font, font_menu_small, black)

    def draw_info_page(self, page, font, font_small, black):
        # mesmo padrão do menu principal: título na caixa no alto, conteúdo centralizado
        # e um botão no fim, tudo com espaçamento calculado
        title, rows, back = page
        self.screen.fill((255, 255, 255))
        cx = self.screen.get_width() // 2

        label = font.render(title, True, black)
        box = label.get_rect(center=(cx, 130)).inflate(40, 24)
        pygame.draw.rect(self.screen, black, box, 2)
        self.screen.blit(label, label.get_rect(center=box.center))

        # linhas "nome: valor" com os nomes alinhados à direita e os valores à esquerda de uma coluna
        names = [font_small.render(name + ':', True, (90, 90, 90)) for name, _ in rows]
        values = [font_small.render(value, True, black) for _, value in rows]
        row_h, gap = 30, 6
        col = 14  # espaço entre a coluna dos nomes e a dos valores
        names_w = max(n.get_width() for n in names)
        values_w = max(v.get_width() for v in values)
        panel = pygame.Rect(0, 0, names_w + col + values_w + 48, len(rows) * (row_h + gap) - gap + 28)
        panel.midtop = (cx, 205)
        pygame.draw.rect(self.screen, black, panel, 1)
        split = panel.x + 24 + names_w
        for k, (name, value) in enumerate(zip(names, values)):
            y = panel.y + 14 + k * (row_h + gap) + row_h // 2
            self.screen.blit(name, name.get_rect(midright=(split, y)))
            self.screen.blit(value, value.get_rect(midleft=(split + col, y)))

        label = font.render(back, True, black)
        button = label.get_rect().inflate(48, 0)
        button.height = 38
        button.midtop = (cx, panel.bottom + 40)
        pygame.draw.rect(self.screen, black, button, 1)
        self.screen.blit(label, label.get_rect(center=button.center))

    def mouse_collision(self, mouse_position):
        self.mouse_rect = pygame.draw.rect(self.screen, [self.r, self.g, self.b], (mouse_position[0], mouse_position[1], 10, 10))

    '''
    def rgb(self):
        while True:
            for i in range(1):
                if self.r <= 255 and self.g == 255 and self.b == 255:
                    self.r -= 1
                    if self.r == 0:
                        self.white_cyan = True
                        self.yellow_green = False
                    # branco para azul ciano
                if self.r == 0 and self.g <= 255 and self.b == 255 and self.white_cyan == True:
                    self.g -= 1
                    if self.g == 0:
                        self.cyan_blue = True
                        self.white_cyan = False
                    # azul ciano para azul
                if self.r >= 0 and self.g == 0 and self.b == 255 and self.cyan_blue == True:
                    if self.r != 255:
                        self.r += 1
                        if self.r == 255 and self.b == 255:
                            self.blue_pink = True
                            self.cyan_blue = False
                    # azul para rosa
                if self.r <= 255 and self.g == 0 and self.b <= 255 and self.blue_pink == True:
                    self.b -= 1
                    if self.b == 0:
                        self.pink_red = True
                        self.blue_pink = False
                    # rosa para vermelho
                if self.r <= 255 and self.g >= 0 and self.b >= 0 and self.pink_red == True:
                    if self.g != 255:
                        self.g += 1
                        if self.r == 255 and self.g == 255:
                            self.red_yellow = True
                            self.pink_red = False

                    # vermelho para amarelo
                if self.r <= 255 and self.g == 255 and self.b == 0 or self.b == 1 and self.red_yellow == True:
                    self.r -= 1
                    if self.r == 0:
                        self.yellow_green = True
                        self.red_yellow = False
                    # amarelo para verde
                if self.r >= 0 and self.g == 255 and self.b >= 0 and self.yellow_green == True:
                    if self.r != 255 and self.b != 255:
                        self.r += 1
                        self.b += 1
                print(self.r, self.g, self.b)
                time.sleep(0.1)
    '''
    def game_over_screen(self, language, font, font_huge, black):
        title, hint = ('Jogo finalizado', 'Espaço joga de novo  ·  Esc escolhe outra fase') if language == 'PT-BR' \
            else ('Game over', 'Space to play again  ·  Esc to choose another level')
        self.screen.fill((255, 255, 255))
        center_x = self.screen.get_width() // 2
        self.screen.blit(font_huge.render(title, True, black), font_huge.render(title, True, black).get_rect(center=(center_x, 170)))
        label = font.render(hint, True, black)
        rect = label.get_rect(center=(center_x, 326))
        self.screen.blit(label, rect)
        pygame.draw.rect(self.screen, black, rect.inflate(10, 6), 1)  # caixa em volta do texto
