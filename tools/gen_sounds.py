"""Gera os efeitos sonoros do jogo (pasta sounds/) só com a biblioteca padrão.

Rode de novo para recriar os arquivos:  python3 tools/gen_sounds.py
São .wav mono de 22 kHz, pequenos, para funcionarem também na versão de navegador.
"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join(os.path.dirname(__file__), '..', 'sounds')


def square(f, t):
    return 1.0 if math.sin(2 * math.pi * f * t) >= 0 else -1.0


def sine(f, t):
    return math.sin(2 * math.pi * f * t)


def envelope(i, n, attack=0.01, release=0.3):
    # sobe rápido no começo e cai no fim, para não dar estalo
    t = i / n
    if t < attack:
        return t / attack
    if t > 1 - release:
        return max(0.0, (1 - t) / release)
    return 1.0


def tone(freq_start, freq_end, dur, wave_fn=square, vol=0.35, attack=0.01, release=0.3):
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        f = freq_start + (freq_end - freq_start) * i / n
        phase += f / RATE
        out.append(wave_fn(1, phase) * vol * envelope(i, n, attack, release))
    return out


def noise(dur, vol=0.3, release=0.8):
    n = int(RATE * dur)
    return [random.uniform(-1, 1) * vol * envelope(i, n, 0.005, release) for i in range(n)]


def mix(*tracks):
    n = max(len(t) for t in tracks)
    return [sum(t[i] for t in tracks if i < len(t)) for i in range(n)]


PEAK = 0.5  # pico máximo de cada arquivo: deixa folga para vários sons tocarem juntos sem estourar


def save(name, samples):
    # sons com pico acima de PEAK são abaixados até PEAK; os mais baixos ficam como estão
    top = max(abs(s) for s in samples) or 1
    if top > PEAK:
        samples = [s * PEAK / top for s in samples]
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, s)) * 32767)) for s in samples))


def main():
    random.seed(7)
    # passo: um "toc" curto de ruído grave
    step = [s * (1 - i / 600) for i, s in enumerate(noise(0.03, 0.25))]
    save('step.wav', step)

    # fala do NPC: bip curtinho
    save('talk.wav', tone(660, 700, 0.05, vol=0.18, release=0.5))

    # voz: um "blip" curto de vogal (onda quadrada + 2 harmônicos), base para a fala mumble.
    # O jogo toca esse mesmo blip com o tom alterado para cada letra (ver voice.py)
    n = int(RATE * 0.07)
    vowel = [(square(1, i * 220 / RATE) * 0.5 + sine(1, i * 440 / RATE) * 0.3 + sine(1, i * 880 / RATE) * 0.2)
             * 0.35 * envelope(i, n, 0.08, 0.5) for i in range(n)]
    save('voice.wav', vowel)

    # pegar item: arpejo subindo
    save('pickup.wav', tone(523, 523, 0.07, vol=0.25) + tone(659, 659, 0.07, vol=0.25) + tone(1047, 1047, 0.14, vol=0.25))

    # alienígena aparece: sirene descendo e subindo + ruído
    siren = tone(900, 300, 0.35, sine, 0.35, release=0.1) + tone(300, 900, 0.35, sine, 0.35)
    save('alien.wav', mix(siren, noise(0.7, 0.08)))

    # alien andando (loop de 1 s): rosnado + dois passos pesados.
    # Frequências médias (não só grave), senão some em alto-falante de notebook/celular.
    growl = [(square(1, i * 130 / RATE) * 0.35 + sine(1, i * 260 / RATE) * 0.3
              + square(1, i * 195 / RATE) * 0.2 + random.uniform(-1, 1) * 0.15)
             * (0.55 + 0.45 * sine(1, i * 4 / RATE)) * 0.55 for i in range(RATE)]
    step_hit = mix([s * (1 - i / 3000) for i, s in enumerate(tone(160, 60, 0.14, sine, 0.9, release=0.9))],
                   noise(0.06, 0.5))
    alien_loop = mix(growl, step_hit, [0] * (RATE // 2) + step_hit)
    save('alien_loop.wav', alien_loop[:RATE])

    # chefe surge: acorde grave
    save('boss.wav', mix(tone(110, 90, 1.0, vol=0.2), tone(165, 135, 1.0, vol=0.15), noise(1.0, 0.06)))

    # game over: três notas descendo + explosão
    save('game_over.wav', tone(392, 392, 0.18, vol=0.3) + tone(330, 330, 0.18, vol=0.3) + tone(262, 130, 0.5, vol=0.3) + noise(0.4, 0.3))

    # vitória: fanfarra subindo
    fanfare = []
    for note, dur in ((523, 0.12), (659, 0.12), (784, 0.12), (1047, 0.3), (784, 0.1), (1047, 0.5)):
        fanfare += mix(tone(note, note, dur, vol=0.22), tone(note / 2, note / 2, dur, sine, 0.15))
    save('victory.wav', fanfare)

    # ataque do alien: chiado rápido (garra cortando o ar) + rosnado curto
    swipe = [random.uniform(-1, 1) * 0.5 * math.sin(math.pi * i / int(RATE * 0.12)) for i in range(int(RATE * 0.12))]
    roar = tone(260, 120, 0.25, square, 0.3, release=0.6)
    save('attack.wav', mix(swipe, [0] * int(RATE * 0.05) + roar))

    # dano no jogador: impacto grave + nota descendo
    thump = [s * (1 - i / 3000) for i, s in enumerate(tone(140, 50, 0.15, sine, 0.8, release=0.9))]
    save('hurt.wav', mix(thump, tone(520, 260, 0.22, square, 0.2), noise(0.08, 0.25)))

    # alien te avistou: dois bipes agudos subindo, de alerta
    save('spot.wav', tone(700, 1100, 0.08, square, 0.25) + [0] * int(RATE * 0.03) + tone(1100, 1600, 0.14, square, 0.25))

    # alien desconfiou: "hm?" grave que sobe no fim
    save('suspect.wav', tone(220, 200, 0.12, square, 0.18, attack=0.05) + tone(260, 420, 0.16, square, 0.2))

    # tique do relógio nos últimos segundos
    save('tick.wav', tone(1500, 1500, 0.03, sine, 0.25, release=0.7))

    # navegação do menu
    save('select.wav', tone(880, 1320, 0.08, vol=0.2))

    # música de fundo curta em loop (o 01.wav é grande demais para a versão web)
    bass = [110, 110, 131, 98]
    melody = [440, 523, 494, 392, 440, 659, 587, 523]
    loop = []
    for bar in range(4):
        b = tone(bass[bar], bass[bar], 2.0, vol=0.12, attack=0.02, release=0.1)
        m = []
        for k in range(4):
            note = melody[(bar * 2 + k) % len(melody)]
            m += tone(note, note, 0.5, sine, 0.08, attack=0.02, release=0.6)
        loop += mix(b, m)
    save('music.wav', loop)


if __name__ == '__main__':
    main()
