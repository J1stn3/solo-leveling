"""Optional pygame audio; silent no-op if pygame or files are missing."""

from __future__ import annotations

from pathlib import Path

from services.game_world_service import resolve_asset


class AudioService:
    def __init__(self) -> None:
        self._ok = False
        self._sounds: dict[str, object] = {}
        try:
            import pygame

            pygame.mixer.init()
            self._pygame = pygame
            self._ok = True
        except Exception:
            self._pygame = None

    def preload(self) -> None:
        if not self._ok:
            return
        pygame = self._pygame

        def try_load(key: str, candidates: list[tuple[str, ...]]) -> None:
            if key in self._sounds:
                return
            for rel in candidates:
                p = resolve_asset(*rel)
                if not p.is_file():
                    continue
                try:
                    self._sounds[key] = pygame.mixer.Sound(str(p))
                    return
                except pygame.error:
                    continue

        for key, rel in [
            ("attack_player", ("audio", "attack_player.mp3")),
            ("attack_fire_ball", ("audio", "attack_fire_ball.wav")),
            ("attack_enemy", ("audio", "attack_enemy.mp3")),
            ("explosion", ("audio", "explosion.wav")),
            ("interaction", ("audio", "sound_interaction.wav")),
            ("hit_smoke", ("audio", "explosion.wav")),
        ]:
            p = resolve_asset(*rel)
            if p.is_file():
                try:
                    self._sounds[key] = pygame.mixer.Sound(str(p))
                except pygame.error:
                    pass
        try_load(
            "game_over",
            [
                ("audio", "game_over.wav"),
                ("audio", "game_over.mp3"),
                ("audio", "sound_game_over.wav"),
            ],
        )
        try_load(
            "victory",
            [
                ("audio", "victory.wav"),
                ("audio", "victory.mp3"),
                ("audio", "sound_victory.wav"),
            ],
        )

    def play_sfx(self, name: str, volume: float = 0.5) -> None:
        s = self._sounds.get(name)
        if not s or not self._ok:
            return
        ch = s.play()
        if ch:
            ch.set_volume(volume)

    def play_bgm(self, which: str) -> None:
        if not self._ok:
            return
        pygame = self._pygame
        pygame.mixer.music.stop()
        rel = ("audio", "battle_boss.mp3") if which == "boss" else ("audio", "sound_bg.mp3")
        p = resolve_asset(*rel)
        if not p.is_file():
            return
        try:
            pygame.mixer.music.load(str(p))
            pygame.mixer.music.play(-1)
        except pygame.error:
            pass

    def stop_bgm(self) -> None:
        if self._ok and self._pygame:
            self._pygame.mixer.music.stop()

    def route_event(self, event: str) -> None:
        if event == "attack_player":
            self.play_sfx("attack_player", 0.4)
        elif event == "attack_fire_ball":
            self.play_sfx("attack_fire_ball", 0.3)
        elif event == "attack_enemy":
            self.play_sfx("attack_enemy", 0.4)
        elif event == "explosion":
            self.play_sfx("explosion", 0.6)
        elif event == "hit_smoke":
            self.play_sfx("hit_smoke", 0.25)
        elif event == "interaction":
            self.play_sfx("interaction", 0.4)
        elif event == "bgm_boss":
            self.play_bgm("boss")
        elif event == "bgm_explore":
            self.play_bgm("explore")
        elif event == "game_over":
            self.play_sfx("game_over", 0.55)
        elif event == "victory":
            self.play_sfx("victory", 0.55)
