import asyncio
import pygame  # noqa: F401  o pygbag só baixa o pygame no navegador se ele for importado aqui no main.py
from game import Game

# o pygbag (versão para navegador) exige que o main.py rode o jogo com asyncio
asyncio.run(Game().run())
