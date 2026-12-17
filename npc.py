import pygame

# falas de cada NPC, por idioma. E avança, T volta.
DIALOGUES = {
    'assessora': {
        'PT-BR': [
            'Olá! Você também ouviu os barulhos no Salão Oval?',
            'Tem um alienígena escondido aqui na Casa Branca.',
            'Dizem que ele aparece quando o relógio chega a zero.',
            'Deixei um objeto aqui na sala. Pegue, vai precisar.',
            'Boa sorte. E não fique parado no mesmo lugar!',
        ],
        'EN-US': [
            'Hi! Did you hear those noises in the Oval Office too?',
            "There's an alien hiding here in the White House.",
            'They say it shows up when the clock hits zero.',
            'I left something in this room. Take it, you will need it.',
            "Good luck. And don't stay in one place!",
        ],
    },
    'seguranca': {
        'PT-BR': [
            'Alto lá! Ah, é você. Que susto.',
            'O alarme disparou faz uns minutos.',
            'Vi uma luz verde saindo do Salão Oval.',
            'Deixei uma coisa no chão desta sala. Pegue.',
            'Se ouvir passos estranhos, corra.',
        ],
        'EN-US': [
            "Freeze! Oh, it's you. You scared me.",
            'The alarm went off a few minutes ago.',
            'I saw a green light coming out of the Oval Office.',
            'I dropped something on the floor of this room. Grab it.',
            'If you hear strange footsteps, run.',
        ],
    },
    'cientista': {
        'PT-BR': [
            'Shh... estou analisando uma amostra.',
            'Isso não veio de nenhum ser da Terra.',
            'Junte os três objetos e ele vai se revelar.',
            'O meu está aqui mesmo, em algum canto da sala.',
            'Depois disso... só te resta escapar.',
        ],
        'EN-US': [
            "Shh... I'm analyzing a sample.",
            "This didn't come from any creature on Earth.",
            'Gather the three objects and it will reveal itself.',
            'Mine is right here, somewhere in this room.',
            'After that... all you can do is escape.',
        ],
    },
}


class NPC:
    def __init__(self, image, item_image, dialogue_key):
        self.image = pygame.image.load(image).convert_alpha()
        self.rect = self.image.get_rect()
        self.image_item = pygame.image.load(item_image).convert_alpha()
        self.rect_item = self.image_item.get_rect()
        self.dialogue_key = dialogue_key
        self.line = 0  # fala atual
        self.room = None  # sala onde o NPC nasceu

    def lines(self, language):
        return DIALOGUES[self.dialogue_key].get(language, DIALOGUES[self.dialogue_key]['PT-BR'])

    def dialogue_text(self, language):
        return self.lines(language)[self.line]

    def change_line(self, step, language):
        # avança/volta a fala sem passar do começo nem do fim
        self.line = max(0, min(self.line + step, len(self.lines(language)) - 1))

    def finished(self, language):
        # chegou na última fala
        return self.line == len(self.lines(language)) - 1
