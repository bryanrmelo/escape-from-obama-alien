import os
import pygame

# efeitos gerados por tools/gen_sounds.py
def sound_path(name):
    # no navegador o pygbag só aceita OGG: o deploy converte os .wav para .ogg (ver pages.yml)
    ogg = f'sounds/{name}.ogg'
    return ogg if os.path.exists(ogg) else f'sounds/{name}.wav'


EFFECTS = ('step', 'talk', 'pickup', 'alien', 'boss', 'game_over', 'tick', 'select', 'alien_loop', 'victory')


class Sound:
    """Toca música e efeitos. Se o áudio não estiver disponível, tudo vira silêncio sem quebrar o jogo."""

    def __init__(self, config):
        self.volume = config.volume
        self.effects = {}
        self.music_playing = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            for name in EFFECTS:
                self.effects[name] = pygame.mixer.Sound(sound_path(name))
                self.effects[name].set_volume(self.volume)
            self.effects['alien_loop'].set_volume(1.0)  # o volume dele é controlado pela distância
        except pygame.error:
            self.effects = {}

    def play(self, name):
        effect = self.effects.get(name)
        if effect:
            effect.play()

    def play_music(self):
        # no computador usa a música original; na versão web (sem a pasta musics) usa o loop curto
        if self.music_playing or not self.effects:
            return
        path = 'musics/01.wav' if os.path.exists('musics/01.wav') else sound_path('music')
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.volume * 0.6)
            pygame.mixer.music.play(loops=-1)
            self.music_playing = True
        except pygame.error:
            pass

    def set_alien(self, volume):
        # loop do alien; volume 0 para parar
        effect = self.effects.get('alien_loop')
        if not effect:
            return
        if volume <= 0:
            effect.stop()
            self.alien_channel = None
            return
        if not getattr(self, 'alien_channel', None) or not self.alien_channel.get_busy():
            self.alien_channel = effect.play(loops=-1)
        # só muda o volume quando a diferença é perceptível: mudar todo quadro gera estalos
        if self.alien_channel and abs(self.alien_channel.get_volume() - volume) > 0.02:
            self.alien_channel.set_volume(volume)

    def stop_music(self):
        if self.music_playing:
            pygame.mixer.music.stop()
            self.music_playing = False
