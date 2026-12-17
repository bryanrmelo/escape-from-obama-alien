"""Fala "mumble" dos personagens.

Segue a ideia do pacote audio do unitoftime/flow (PlayPitched / PlayCounted / Semitones):
um único blip de voz é tocado com o tom alterado (reamostrado), o que também o deixa mais
curto ou mais longo, e um contador limita quantas cópias tocam ao mesmo tempo.
Cada personagem tem um tom base e cada letra desloca o tom alguns semitons.
"""
import array
import pygame
from sound import sound_path

MAX_OVERLAP = 2  # cópias do blip tocando ao mesmo tempo (o contador do PlayCounted)
SEMITONE_RANGE = range(-12, 13)  # tons pré-calculados

# variação por vogal (soa mais como fala) e por consoante
VOWEL_SHIFT = {'a': 0, 'e': 2, 'i': 4, 'o': -2, 'u': -3}


def semitones(n):
    # Semitones(0) == 1 (sem mudança), Semitones(12) == 2 (uma oitava acima)
    return 2 ** (n / 12)


class Voice:
    def __init__(self, path=None, volume=0.5):
        self.blips = {}  # semitom -> pygame.mixer.Sound já reamostrado
        self.channels = []
        try:
            mix = pygame.mixer.get_init()
            if not mix:
                return
            rate, size, out_channels = mix
            if size != -16:
                return
            # carrega pelo próprio pygame (funciona com .wav e .ogg) e pega as amostras cruas,
            # já no formato do mixer: 16 bits, com os canais intercalados. Fica só com o 1º canal
            raw = array.array('h', pygame.mixer.Sound(path or sound_path('voice')).get_raw())
            src = raw[::out_channels]
            src_rate = rate
            for n in SEMITONE_RANGE:
                # reamostragem: pitch > 1 lê a amostra mais rápido (mais agudo e mais curto)
                step = semitones(n) * src_rate / rate
                self.blips[n] = self.make_sound(src, step, size, out_channels, volume)
        except (pygame.error, OSError, ValueError):
            self.blips = {}

    @staticmethod
    def make_sound(src, step, size, out_channels, volume):
        out = array.array('h')
        pos = 0.0
        last = len(src) - 1
        while pos < last:
            i = int(pos)
            frac = pos - i
            v = int(src[i] * (1 - frac) + src[i + 1] * frac)  # interpolação linear
            for _ in range(out_channels):
                out.append(v)
            pos += step
        if size == -16:  # formato padrão do mixer: inteiro de 16 bits com sinal
            sound = pygame.mixer.Sound(buffer=out.tobytes())
        else:
            raise ValueError('formato de mixer não suportado')
        sound.set_volume(volume)
        return sound

    def playing(self):
        self.channels = [c for c in self.channels if c.get_busy()]
        return len(self.channels)

    def say(self, letter, base_pitch):
        """Toca o blip de uma letra. base_pitch é o tom do personagem, em semitons."""
        if not self.blips or not letter.isalpha():
            return
        if self.playing() >= MAX_OVERLAP:
            return
        low = letter.lower()
        # a mesma letra sempre dá o mesmo tom, então a mesma frase soa sempre igual
        shift = VOWEL_SHIFT.get(low, (ord(low) * 7) % 5 - 2)
        n = max(min(base_pitch + shift, SEMITONE_RANGE[-1]), SEMITONE_RANGE[0])
        channel = self.blips[n].play()
        if channel:
            self.channels.append(channel)
