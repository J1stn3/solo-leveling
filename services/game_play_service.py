"""
Gameplay rules: movement, combat, pickups, story beats, projectiles.
Uses `GameModel` as the authoritative state bag; no UI imports.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Callable

import constants as C
from models.enemy_model import EnemyModel
from models.game_model import (
    DoorModel,
    FloatingTextModel,
    GameModel,
    KeyPickupModel,
    MeleeSwingModel,
    PotionModel,
    ProjectileModel,
    SpikesModel,
    _enemy_level_multipliers,
    _patrol_loop,
)
from models.player_model import PlayerModel
from services import enemy_ai_service as ai
from services import game_world_service as gw

if TYPE_CHECKING:
    from services.audio_service import AudioService

Rect = gw.Rect


class GamePlayService:
    """Pure simulation service; views poll `GameModel` after each tick."""

    def __init__(self, audio: AudioService | None = None) -> None:
        self._audio = audio

    def _play(self, name: str) -> None:
        if self._audio:
            self._audio.route_event(name)

    def dynamic_collision(self, game: GameModel) -> list[Rect]:
        rects = list(game.static_collision)
        for d in game.doors:
            if not d.open:
                rects.append(d.hit_rect())
        return rects

    def move_player(self, game: GameModel, ix: float, iy: float, dt: float) -> None:
        p = game.player
        if p.dead or game.in_dialog() or game.paused:
            return
        p.moving = abs(ix) + abs(iy) > 0.01
        if not p.moving:
            return
        length = math.hypot(ix, iy) or 1.0
        ix /= length
        iy /= length
        p.facing = (ix, iy)
        speed = p.speed * dt
        dx = ix * speed + p.kb_x * dt
        dy = iy * speed + p.kb_y * dt
        rects = self.dynamic_collision(game)
        pr = p.rect()
        px, py = gw.resolve_axis(pr, dx, 0, rects)
        pr2 = (px, py, pr[2], pr[3])
        px, py = gw.resolve_axis(pr2, 0, dy, rects)
        p.x, p.y = px, py
        p.x = gw.clamp(p.x, 0, C.MAP_W * C.TILE_SIZE - p.w)
        p.y = gw.clamp(p.y, 0, C.MAP_H * C.TILE_SIZE - p.h)
        drag = math.exp(-C.KNOCKBACK_DRAG * dt)
        p.kb_x *= drag
        p.kb_y *= drag

    def try_melee(self, game: GameModel) -> None:
        p = game.player
        if p.dead or game.in_dialog() or game.paused:
            return
        if p.melee_cooldown > 0 or p.stamina < C.PLAYER_MELEE_STAMINA:
            return
        p.stamina -= C.PLAYER_MELEE_STAMINA
        p.melee_cooldown = C.MELEE_COOLDOWN
        p.anim_attack = 0.18
        self._play("attack_player")
        fx, fy = p.facing
        dist = C.TILE_SIZE * 0.6
        cx = p.x + p.w * 0.5 + fx * dist - C.TILE_SIZE * 0.5
        cy = p.y + p.h * 0.5 + fy * dist - C.TILE_SIZE * 0.5
        game.melee_swings.append(MeleeSwingModel(cx, cy, C.TILE_SIZE, C.TILE_SIZE, C.PLAYER_MELEE_DAMAGE, 0.25))

    def try_ranged(self, game: GameModel) -> None:
        p = game.player
        if p.dead or game.in_dialog() or game.paused:
            return
        if p.ranged_cooldown > 0 or p.stamina < C.PLAYER_RANGE_STAMINA:
            return
        p.stamina -= C.PLAYER_RANGE_STAMINA
        p.ranged_cooldown = C.RANGED_COOLDOWN
        self._play("attack_fire_ball")
        fx, fy = p.facing
        sp = C.TILE_SIZE * 2.5 * 1.2
        game.projectiles.append(
            ProjectileModel(
                x=p.x + p.w * 0.5,
                y=p.y + p.h * 0.5,
                vx=fx * sp,
                vy=fy * sp,
                radius=C.TILE_SIZE * 0.2,
                damage=C.PLAYER_RANGE_DAMAGE,
                from_player=True,
            )
        )

    def try_use_potion(self, game: GameModel) -> None:
        p = game.player
        if p.dead or game.in_dialog() or game.paused:
            return
        n = p.inventory.get(C.ITEM_POTION, 0)
        if n <= 0 or p.life >= p.max_life:
            return
        p.inventory[C.ITEM_POTION] = n - 1
        p.life = min(p.max_life, p.life + C.POTION_HEAL)
        self._play("interaction")

    def _damage_enemy(self, game: GameModel, e: EnemyModel, dmg: float) -> None:
        if e.dead:
            return
        e.life -= dmg
        px, py = game.player.center()
        ex, ey = e.center()
        kx, ky = ai.impulse_away(px, py, ex, ey, C.KNOCKBACK_FORCE_ENEMY)
        e.kb_x += kx
        e.kb_y += ky
        cx, cy = e.center()
        game.float_text.append(FloatingTextModel(cx, cy, str(int(dmg)), 0.6, "#FFFFFF"))
        if e.life <= 0:
            e.dead = True
            e.life = 0
            e.death_anim = 0.35
            if e.kind == "boss":
                for c in game.boss_children:
                    c.dead = True
                game.boss_children.clear()
                self._play("explosion")
            else:
                self._play("hit_smoke")

    def _damage_player(self, game: GameModel, dmg: float, attacker: EnemyModel | None = None) -> None:
        p = game.player
        if p.dead or p.hurt_cd > 0:
            return
        p.life -= dmg
        p.hurt_cd = 0.4
        if attacker:
            ax, ay = attacker.center()
            px, py = p.center()
            kx, ky = ai.impulse_away(ax, ay, px, py, C.KNOCKBACK_FORCE_PLAYER)
            p.kb_x += kx
            p.kb_y += ky
        cx, cy = p.center()
        game.float_text.append(FloatingTextModel(cx, cy, str(int(dmg)), 0.6, "#FF9800"))
        if p.life <= 0:
            p.dead = True
            p.life = 0
            game.game_over = True
            self._play("game_over")

    def _pickups(self, game: GameModel) -> None:
        if game.in_dialog() or game.paused:
            return
        p = game.player
        pr = p.rect()
        for k in game.keys:
            if k.taken:
                continue
            if gw.aabb_overlap(pr, (k.x, k.y, k.w, k.h)):
                k.taken = True
                p.inventory[C.ITEM_KEY] = 1
                self._play("interaction")
        for pot in game.potions:
            if pot.taken:
                continue
            cur = p.inventory.get(C.ITEM_POTION, 0)
            if cur >= C.MAX_POTION_STACK:
                continue
            if gw.aabb_overlap(pr, (pot.x, pot.y, pot.w, pot.h)):
                pot.taken = True
                p.inventory[C.ITEM_POTION] = cur + 1
                self._play("interaction")
        for d in game.doors:
            if d.open or not gw.aabb_overlap(pr, d.hit_rect()):
                continue
            if p.inventory.get(C.ITEM_KEY, 0) > 0:
                p.inventory[C.ITEM_KEY] = 0
                d.open = True
                self._play("interaction")
            else:
                game.dialog_kind = "door"
                game.needs_ui_talk = True
                game.dialog_queue = [("player", "door_without_key")]
                game.pending_dialog = "talk"

    def _spikes_damage(self, game: GameModel, dt: float) -> None:
        if game.in_dialog() or game.paused:
            return
        game.spike_cycle += dt
        cycle = 1.0
        t = game.spike_cycle % cycle
        if t <= cycle * 0.85:
            return
        pr = game.player.rect()
        for s in game.spikes:
            if gw.aabb_overlap(pr, (s.x, s.y, s.w, s.h)):
                self._damage_player(game, C.SPIKE_DAMAGE * dt * 3, None)

    def _boss_logic(self, game: GameModel, dt: float) -> None:
        boss = next((e for e in game.enemies if e.kind == "boss" and not e.dead), None)
        if not boss:
            return
        px, py = game.player.center()
        bx, by = boss.center()
        dist = math.hypot(px - bx, py - by)
        if not game.boss_intro_shown and dist < C.BOSS_FIRST_SEE:
            game.boss_intro_shown = True
            game.camera_target = "boss"
            game.camera_zoom = 2.0
            game.dialog_kind = "boss"
            game.needs_ui_talk = True
            game.dialog_queue = [
                ("kid", "talk_kid_1"),
                ("boss", "talk_boss_1"),
                ("player", "talk_player_3"),
                ("boss", "talk_boss_2"),
            ]
            game.pending_dialog = "talk"
            return
        if game.boss_fight_started:
            game.boss_summon_timer += dt
            if boss.life < 150 and game.boss_summon_idx == 0:
                if game.boss_summon_timer > C.BOSS_SUMMON_INTERVAL:
                    game.boss_summon_timer = 0.0
                    self._boss_summon(game, boss, 0)
                    game.boss_summon_idx = 1
            elif boss.life < 100 and game.boss_summon_idx == 1:
                if game.boss_summon_timer > C.BOSS_SUMMON_INTERVAL:
                    game.boss_summon_timer = 0.0
                    self._boss_summon(game, boss, 1)
                    game.boss_summon_idx = 2
            elif boss.life < 50 and game.boss_summon_idx == 2:
                if game.boss_summon_timer > C.BOSS_SUMMON_INTERVAL:
                    game.boss_summon_timer = 0.0
                    self._boss_summon(game, boss, 2)
                    game.boss_summon_idx = 3

    def on_boss_dialog_finished(self, game: GameModel) -> None:
        game.dialog_queue.clear()
        game.pending_dialog = None
        game.dialog_kind = None
        game.camera_target = "player"
        game.camera_zoom = 1.0
        game.boss_fight_started = True
        self._play("interaction")
        self._boss_spawn_pair_imps(game)
        self._play("bgm_boss")

    def _boss_spawn_pair_imps(self, game: GameModel) -> None:
        boss = next((e for e in game.enemies if e.kind == "boss" and not e.dead), None)
        if not boss:
            return
        for ox, oy in ((-boss.w * 2, 0), (-boss.w * 2, boss.w)):
            self._spawn_imp(game, boss.x + ox, boss.y + oy, child=True)

    def _spawn_imp(self, game: GameModel, x: float, y: float, child: bool = False) -> None:
        hp_m, dmg_m = _enemy_level_multipliers(game.dungeon_level)
        w, h = C.TILE_SIZE * 0.8, C.TILE_SIZE * 0.8
        cx, cy = x + w * 0.5, y + h * 0.5
        half = C.BOSS_CHILD_PATROL_HALF if child else C.IMP_PATROL_HALF
        patrol = _patrol_loop(cx, cy, half)
        e = EnemyModel(
            x=x,
            y=y,
            w=w,
            h=h,
            life=C.IMP_LIFE * hp_m,
            max_life=C.IMP_LIFE * hp_m,
            speed=C.IMP_SPEED,
            kind="imp",
            vision=C.IMP_VISION,
            damage=C.IMP_ATTACK * dmg_m,
            attack_interval=C.IMP_ATTACK_INTERVAL,
            is_boss_child=child,
            eid=1000 + len(game.enemies),
            patrol=patrol,
        )
        game.enemies.append(e)
        if child:
            game.boss_children.append(e)

    def _spawn_mini(self, game: GameModel, x: float, y: float) -> None:
        hp_m, dmg_m = _enemy_level_multipliers(game.dungeon_level)
        e = EnemyModel(
            x=x,
            y=y,
            w=C.TILE_SIZE * 0.68,
            h=C.TILE_SIZE * 0.93,
            life=C.MINI_LIFE * hp_m,
            max_life=C.MINI_LIFE * hp_m,
            speed=C.MINI_SPEED,
            kind="mini_boss",
            vision=C.MINI_VISION_CHASE,
            damage=C.MINI_MELEE * dmg_m,
            attack_interval=C.MINI_MELEE_INTERVAL,
            is_boss_child=True,
            eid=2000 + len(game.enemies),
        )
        game.enemies.append(e)
        game.boss_children.append(e)

    def _boss_summon(self, game: GameModel, boss: EnemyModel, idx: int) -> None:
        px, py = game.player.center()
        bx, by = boss.center()
        dx = px - bx
        dy = py - by
        dist = math.hypot(dx, dy) or 1.0
        dx /= dist
        dy /= dist
        ex = boss.x + dx * boss.w * 2
        ey = boss.y + dy * boss.h * 2
        self._play("explosion")
        if idx == 2:
            self._spawn_mini(game, ex, ey)
        else:
            self._spawn_imp(game, ex, ey, child=True)

    def _wizard_logic(self, game: GameModel) -> None:
        if game.wizard_done or not game.wizard_pos:
            return
        wx, wy, ww, wh = game.wizard_pos
        px, py = game.player.center()
        cx, cy = wx + ww * 0.5, wy + wh * 0.5
        if math.hypot(px - cx, py - cy) < C.TILE_SIZE * 2:
            game.wizard_done = True
            game.dialog_kind = "wizard"
            game.needs_ui_talk = True
            game.dialog_queue = [
                ("wizard", "talk_wizard_1"),
                ("player", "talk_player_1"),
                ("wizard", "talk_wizard_2"),
                ("player", "talk_player_2"),
                ("wizard", "talk_wizard_3"),
            ]
            game.pending_dialog = "talk"
            self._play("interaction")

    def on_wizard_dialog_finished(self, game: GameModel) -> None:
        game.dialog_queue.clear()
        game.pending_dialog = None
        game.dialog_kind = None
        self._play("interaction")

    def _kid_logic(self, game: GameModel) -> None:
        if game.kid_done or not game.kid_rect:
            return
        boss_alive = any(e.kind == "boss" and not e.dead for e in game.enemies)
        if boss_alive:
            return
        if not game.kid_sequence_started:
            game.kid_sequence_started = True
            game.camera_target = "kid"
            game.dialog_kind = "kid"
            game.needs_ui_talk = True
            game.dialog_queue = [
                ("kid", "talk_kid_2"),
                ("player", "talk_player_4"),
            ]
            game.pending_dialog = "talk"
            self._play("interaction")

    def on_kid_dialog_finished(self, game: GameModel) -> None:
        game.dialog_queue.clear()
        game.pending_dialog = None
        game.dialog_kind = None
        game.kid_done = True
        game.camera_target = "player"
        game.victory_pending = True
        game.victory_has_next_dungeon = game.dungeon_level + 1 < C.MAX_DUNGEON_LEVELS
        game.levels_cleared += 1
        self._play("interaction")

    def shift_dialog(self, game: GameModel) -> tuple[str, str] | None:
        if not game.dialog_queue:
            return None
        line = game.dialog_queue.pop(0)
        self._play("interaction")
        return line

    def peek_dialog(self, game: GameModel) -> tuple[str, str] | None:
        if not game.dialog_queue:
            return None
        return game.dialog_queue[0]

    def _enemy_ai(self, game: GameModel, dt: float) -> None:
        rects = self.dynamic_collision(game)
        pr = game.player.rect()
        px, py = game.player.center()
        for e in game.enemies:
            if e.dead:
                e.death_anim = max(0.0, e.death_anim - dt)
                continue
            ai.apply_knockback_decay(e, dt)
            e.hurt_cd = max(0.0, e.hurt_cd - dt)
            e.attack_cd = max(0.0, e.attack_cd - dt)
            if e.kind == "boss":
                ai.move_toward(game, e, px, py, dt, rects)
                self._enemy_try_melee(game, e, pr, dt)
                continue
            if e.kind == "mini_boss":
                dist = math.hypot(px - e.center()[0], py - e.center()[1])
                if dist > C.MINI_VISION_CHASE and dist < C.MINI_VISION_RANGE:
                    self._mini_range_attack(game, e, dt)
                else:
                    ai.move_toward(game, e, px, py, dt, rects)
                    self._enemy_try_melee(game, e, pr, dt)
                continue
            dist = math.hypot(px - e.center()[0], py - e.center()[1])
            if dist < e.vision:
                ai.move_toward(game, e, px, py, dt, rects)
                self._enemy_try_melee(game, e, pr, dt)
            elif e.patrol:
                ai.patrol_step(e, dt, rects)

    def _mini_range_attack(self, game: GameModel, e: EnemyModel, dt: float) -> None:
        if e.attack_cd > 0:
            return
        e.attack_cd = 1.2
        px, py = game.player.center()
        ex, ey = e.center()
        dx = px - ex
        dy = py - ey
        d = math.hypot(dx, dy) or 1.0
        sp = e.speed * 2.5
        game.projectiles.append(
            ProjectileModel(
                x=ex,
                y=ey,
                vx=dx / d * sp,
                vy=dy / d * sp,
                radius=C.TILE_SIZE * 0.2,
                damage=C.MINI_RANGE,
                from_player=False,
            )
        )
        self._play("attack_fire_ball")

    def _enemy_try_melee(self, game: GameModel, e: EnemyModel, player_rect: Rect, dt: float) -> None:
        if e.attack_cd > 0:
            return
        fx, fy = e.facing
        dist = C.TILE_SIZE * 0.45
        cx = e.x + e.w * 0.5 + fx * dist
        cy = e.y + e.h * 0.5 + fy * dist
        hit = (cx - C.TILE_SIZE * 0.31, cy - C.TILE_SIZE * 0.31, C.TILE_SIZE * 0.62, C.TILE_SIZE * 0.62)
        if gw.aabb_overlap(hit, player_rect):
            e.attack_cd = e.attack_interval
            self._damage_player(game, e.damage, e)
            self._play("attack_enemy")

    def _projectiles(self, game: GameModel, dt: float) -> None:
        rects = self.dynamic_collision(game)
        remaining: list[ProjectileModel] = []
        for proj in game.projectiles:
            proj.ttl -= dt
            if proj.ttl <= 0:
                continue
            proj.x += proj.vx * dt
            proj.y += proj.vy * dt
            cr = (
                proj.x - proj.radius,
                proj.y - proj.radius,
                proj.radius * 2,
                proj.radius * 2,
            )
            if any(gw.aabb_overlap(cr, r) for r in rects):
                if proj.from_player:
                    self._play("explosion")
                continue
            if proj.from_player:
                hit = False
                for e in game.enemies:
                    if e.dead:
                        continue
                    if gw.aabb_overlap(cr, e.rect()):
                        self._damage_enemy(game, e, proj.damage)
                        hit = True
                        break
                if hit:
                    self._play("explosion")
                    continue
            else:
                if gw.aabb_overlap(cr, game.player.rect()):
                    self._damage_player(game, proj.damage, None)
                    self._play("explosion")
                    continue
            remaining.append(proj)
        game.projectiles = remaining

    def _melee_swings(self, game: GameModel, dt: float) -> None:
        rects = self.dynamic_collision(game)
        kept: list[MeleeSwingModel] = []
        for m in game.melee_swings:
            m.ttl -= dt
            if m.ttl <= 0:
                continue
            mr = (m.x, m.y, m.w, m.h)
            for e in game.enemies:
                if e.dead:
                    continue
                if e.eid in m.hit_ids:
                    continue
                if gw.aabb_overlap(mr, e.rect()):
                    m.hit_ids.add(e.eid)
                    self._damage_enemy(game, e, m.damage)
            kept.append(m)
        game.melee_swings = kept

    def _see_enemy_emote(self, game: GameModel) -> None:
        p = game.player
        if p.dead:
            return
        px, py = p.center()
        seen = any(
            not e.dead and math.hypot(px - e.center()[0], py - e.center()[1]) < C.ENEMY_EMOTE_RADIUS
            for e in game.enemies
        )
        if seen and not p.saw_enemy:
            p.saw_enemy = True
            p.emote_timer = 0.8
        if not seen:
            p.saw_enemy = False

    def camera_center(self, game: GameModel) -> tuple[float, float]:
        if game.camera_target == "boss":
            b = next((e for e in game.enemies if e.kind == "boss"), None)
            if b and not b.dead:
                return b.center()
        if game.camera_target == "kid" and game.kid_rect:
            kx, ky, kw, kh = game.kid_rect
            return (kx + kw * 0.5, ky + kh * 0.5)
        return game.player.center()

    def _smooth_camera(self, game: GameModel, dt: float) -> None:
        tx, ty = self.camera_center(game)
        t = min(1.0, C.CAMERA_LERP * dt)
        game.camera_smooth_x += (tx - game.camera_smooth_x) * t
        game.camera_smooth_y += (ty - game.camera_smooth_y) * t

    def tick(self, game: GameModel, dt: float) -> None:
        if game.game_over or game.paused:
            self._smooth_camera(game, dt)
            return
        game.time += dt
        p = game.player
        if not p.dead:
            p.hurt_cd = max(0.0, p.hurt_cd - dt)
            p.emote_timer = max(0.0, p.emote_timer - dt)
            p.melee_cooldown = max(0.0, p.melee_cooldown - dt)
            p.ranged_cooldown = max(0.0, p.ranged_cooldown - dt)
            p.anim_attack = max(0.0, p.anim_attack - dt)
            p.stamina_tick += dt
            if p.stamina_tick >= C.STAMINA_REGEN_INTERVAL:
                p.stamina_tick = 0.0
                p.stamina = min(C.PLAYER_STAMINA_MAX, p.stamina + C.STAMINA_REGEN)
            self._see_enemy_emote(game)
            self._pickups(game)
            self._spikes_damage(game, dt)
        if not game.in_dialog():
            self._boss_logic(game, dt)
            self._wizard_logic(game)
            self._kid_logic(game)
        if not game.in_dialog():
            self._enemy_ai(game, dt)
        if not game.in_dialog():
            self._projectiles(game, dt)
            self._melee_swings(game, dt)
        for ft in game.float_text[:]:
            ft.ttl -= dt
            ft.y -= 20 * dt
            if ft.ttl <= 0:
                game.float_text.remove(ft)
        self._smooth_camera(game, dt)
