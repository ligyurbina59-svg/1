"""
MN24 AI MOTOR RACING — v1.0
A complete, asset-free motorcycle racing game built with Python + Pygame.

Controls:
  UP / W       Accelerate
  DOWN / S     Brake
  LEFT / A     Steer left
  RIGHT / D    Steer right
  SPACE        Nitro boost
  P            Pause / resume
  R            Restart race
  ESC          Quit

Run:
  python -m pip install pygame
  python mn24_ai_motor_racing.py
"""
import math
import random
import sys
import pygame

WIDTH, HEIGHT = 1000, 700
FPS = 60
ROAD_WIDTH = 520
ROAD_LEFT = (WIDTH - ROAD_WIDTH) // 2
ROAD_RIGHT = ROAD_LEFT + ROAD_WIDTH
HORIZON = 115
PLAYER_Y = HEIGHT - 150
TOTAL_LAPS = 3
AI_COUNT = 5

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("MN24 AI MOTOR RACING")
clock = pygame.time.Clock()
FONT = pygame.font.SysFont("arial", 22, bold=True)
SMALL = pygame.font.SysFont("arial", 16)
BIG = pygame.font.SysFont("arial", 54, bold=True)
TITLE = pygame.font.SysFont("arial", 34, bold=True)

WHITE = (245, 247, 250)
BLACK = (12, 16, 23)
CYAN = (0, 220, 235)
YELLOW = (255, 210, 40)
RED = (235, 65, 75)
GREEN = (55, 210, 125)
ROAD = (55, 59, 68)
GRASS = (27, 112, 65)
DARK_GRASS = (20, 87, 51)

def clamp(value, low, high):
    return max(low, min(high, value))

def draw_text(surface, text, font, color, pos, center=False):
    img = font.render(str(text), True, color)
    rect = img.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(img, rect)

def motorcycle(surface, x, y, color, scale=1.0, lean=0):
    """Draw a stylized motorcycle without external image assets."""
    w, h = int(30 * scale), int(66 * scale)
    body = pygame.Surface((w + 20, h + 12), pygame.SRCALPHA)
    cx = (w + 20) // 2
    pygame.draw.ellipse(body, (8, 8, 12), (cx-7*scale, 3*scale, 14*scale, 23*scale))
    pygame.draw.ellipse(body, (8, 8, 12), (cx-7*scale, h-22*scale, 14*scale, 23*scale))
    pygame.draw.polygon(body, color, [
        (cx, 15*scale), (cx+10*scale, 29*scale),
        (cx+6*scale, 48*scale), (cx, 55*scale),
        (cx-6*scale, 48*scale), (cx-10*scale, 29*scale)
    ])
    pygame.draw.polygon(body, (220, 235, 245), [
        (cx, 18*scale), (cx+5*scale, 28*scale), (cx, 34*scale), (cx-5*scale, 28*scale)
    ])
    pygame.draw.line(body, (190, 195, 205), (cx-12*scale, 22*scale),
                     (cx+12*scale, 22*scale), max(1, int(3*scale)))
    rotated = pygame.transform.rotate(body, lean)
    surface.blit(rotated, rotated.get_rect(center=(int(x), int(y))))

class RiderAI:
    """Rule-based racing opponent with lane selection and speed adaptation."""
    def __init__(self, index):
        self.index = index
        self.x = random.choice([-150, -70, 70, 150]) + random.randint(-15, 15)
        self.distance = random.uniform(100, 800)
        self.speed = random.uniform(145, 205)
        self.target_speed = self.speed
        self.lane = self.x
        self.color = random.choice([
            (245, 80, 75), (255, 150, 35), (170, 100, 245),
            (80, 170, 255), (245, 235, 80)
        ])
        self.skill = random.uniform(0.78, 1.12)
        self.finished = False

    def update(self, dt, player_speed, player_x, track_curve, traffic):
        # AI reacts to the road curvature and player/other riders.
        curve_avoidance = -track_curve * 0.18
        desired_lane = self.lane + curve_avoidance
        for other in traffic:
            if other is self:
                continue
            if abs(other.distance - self.distance) < 75 and abs(other.x - self.x) < 48:
                desired_lane += -85 if self.x > 0 else 85
        if abs(self.distance) < 110 and abs(player_x - self.x) < 48:
            desired_lane += -90 if self.x > 0 else 90
        desired_lane = clamp(desired_lane, -ROAD_WIDTH * .38, ROAD_WIDTH * .38)
        self.x += (desired_lane - self.x) * min(1, dt * 2.0)

        self.target_speed = (175 + self.skill * 34) * (0.88 if abs(track_curve) > 1.4 else 1)
        self.speed += (self.target_speed - self.speed) * min(1, dt * 1.5)
        self.distance -= (self.speed - player_speed) * dt
        if self.distance < -1800:
            self.distance += 3000
        if self.distance > 2400:
            self.distance = 2400

class Game:
    def __init__(self):
        self.state = "menu"
        self.reset()

    def reset(self):
        self.player_x = 0.0
        self.speed = 0.0
        self.max_speed = 260.0
        self.nitro = 100.0
        self.distance = 0.0
        self.lap = 1
        self.lap_distance = 0.0
        self.elapsed = 0.0
        self.road_offset = 0.0
        self.curve = 0.0
        self.curve_target = 0.0
        self.curve_timer = 0.0
        self.damage = 0
        self.score = 0
        self.countdown = 3.0
        self.paused_from = "race"
        self.riders = [RiderAI(i) for i in range(AI_COUNT)]
        self.flash = 0.0
        self.message = "GET READY!"
        self.message_timer = 2.0

    def road_curve(self):
        return math.sin(self.distance / 900) * 1.2 + math.sin(self.distance / 430) * .45

    def update(self, dt, keys):
        if self.state != "race":
            return
        if self.countdown > 0:
            self.countdown -= dt
            return

        self.elapsed += dt
        accelerating = keys[pygame.K_UP] or keys[pygame.K_w]
        braking = keys[pygame.K_DOWN] or keys[pygame.K_s]
        steering = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        boosting = (keys[pygame.K_SPACE] and self.nitro > 0)

        target = self.max_speed if accelerating else 95
        if braking:
            target = 45
        if boosting:
            target += 85
            self.nitro = max(0, self.nitro - 34 * dt)
        else:
            self.nitro = min(100, self.nitro + 9 * dt)
        self.speed += (target - self.speed) * min(1, dt * (1.8 if braking else 1.05))
        self.speed = clamp(self.speed, 0, 345)

        self.curve = self.road_curve()
        steer_power = 235 * (0.35 + self.speed / 330)
        self.player_x += steering * steer_power * dt
        self.player_x -= self.curve * (self.speed / 260) * 28 * dt
        self.player_x = clamp(self.player_x, -ROAD_WIDTH * .49, ROAD_WIDTH * .49)

        # Track-edge penalty.
        if abs(self.player_x) > ROAD_WIDTH * .405:
            self.speed *= max(.90, 1 - dt * .8)
            self.damage = min(100, self.damage + dt * 5)
            self.flash = .12

        self.distance += self.speed * dt
        self.lap_distance += self.speed * dt
        self.road_offset += self.speed * dt
        self.score += int(self.speed * dt / 4)

        lap_length = 2200
        if self.lap_distance >= lap_length:
            self.lap_distance -= lap_length
            self.lap += 1
            if self.lap > TOTAL_LAPS:
                self.state = "finish"
                self.speed = 0
                return
            self.message = f"LAP {self.lap}"
            self.message_timer = 1.5

        for rider in self.riders:
            rider.update(dt, self.speed, self.player_x, self.curve, self.riders)
            # Collision zone near the player.
            if abs(rider.distance) < 34 and abs(rider.x - self.player_x) < 34:
                rider.distance = 180
                rider.x += 95 if rider.x < self.player_x else -95
                self.speed *= .68
                self.damage = min(100, self.damage + 12)
                self.flash = .25
                self.message = "COLLISION!"
                self.message_timer = .8

        if self.message_timer > 0:
            self.message_timer -= dt
        if self.flash > 0:
            self.flash -= dt

    def draw_road(self):
        screen.fill(GRASS)
        # Grass stripes create a sense of movement.
        stripe_h = 70
        shift = int(self.road_offset * .7) % (stripe_h * 2)
        for y in range(-stripe_h * 2, HEIGHT + stripe_h, stripe_h):
            yy = y + shift
            color = DARK_GRASS if (y // stripe_h) % 2 else GRASS
            pygame.draw.rect(screen, color, (0, yy, WIDTH, stripe_h))
        curve_shift = int(math.sin(self.distance / 900) * 95)
        left = ROAD_LEFT + curve_shift
        right = ROAD_RIGHT + curve_shift
        pygame.draw.rect(screen, ROAD, (left, HORIZON, ROAD_WIDTH, HEIGHT-HORIZON))
        pygame.draw.rect(screen, WHITE, (left, HORIZON, 9, HEIGHT-HORIZON))
        pygame.draw.rect(screen, WHITE, (right-9, HORIZON, 9, HEIGHT-HORIZON))
        # Red/white edge markers.
        marker_shift = int(self.road_offset * 1.1) % 90
        for y in range(HORIZON - 90, HEIGHT, 90):
            yy = y + marker_shift
            if yy > HEIGHT:
                continue
            pygame.draw.rect(screen, RED, (left-13, yy, 13, 44))
            pygame.draw.rect(screen, WHITE, (right, yy, 13, 44))
        # Dashed lane markings.
        dash_shift = int(self.road_offset * 1.3) % 100
        for lane_x in (left + ROAD_WIDTH//3, left + 2*ROAD_WIDTH//3):
            for y in range(HORIZON - 100, HEIGHT, 100):
                yy = y + dash_shift
                pygame.draw.rect(screen, (190, 193, 198), (lane_x-3, yy, 6, 48))
        # Distant horizon and sky.
        pygame.draw.rect(screen, (90, 165, 215), (0, 0, WIDTH, HORIZON))
        pygame.draw.circle(screen, (255, 230, 150), (820, 55), 29)

    def draw_riders(self):
        visible = sorted(self.riders, key=lambda r: r.distance, reverse=True)
        for rider in visible:
            if -220 < rider.distance < 1000:
                depth = clamp(1 - rider.distance / 1150, .25, 1.0)
                y = PLAYER_Y - rider.distance * .53
                x = WIDTH//2 + int(rider.x + math.sin(self.distance/900)*95)
                motorcycle(screen, x, y, rider.color, depth, 0)

    def draw_hud(self):
        pygame.draw.rect(screen, (8, 13, 22), (18, 18, 260, 126), border_radius=12)
        draw_text(screen, f"SPEED  {int(self.speed)} km/h", FONT, WHITE, (34, 30))
        draw_text(screen, f"LAP    {min(self.lap, TOTAL_LAPS)}/{TOTAL_LAPS}", SMALL, CYAN, (34, 65))
        draw_text(screen, f"TIME   {self.elapsed:06.1f}s", SMALL, WHITE, (34, 88))
        draw_text(screen, f"SCORE  {self.score}", SMALL, YELLOW, (34, 110))

        # Nitro meter.
        pygame.draw.rect(screen, (15, 20, 29), (WIDTH-245, 24, 220, 26), border_radius=8)
        pygame.draw.rect(screen, CYAN, (WIDTH-241, 28, int(212*self.nitro/100), 18), border_radius=6)
        draw_text(screen, "NITRO", SMALL, WHITE, (WIDTH-242, 55))
        # Damage meter.
        pygame.draw.rect(screen, (15, 20, 29), (WIDTH-245, 82, 220, 20), border_radius=6)
        pygame.draw.rect(screen, RED, (WIDTH-241, 86, int(212*self.damage/100), 12), border_radius=4)
        draw_text(screen, "DAMAGE", SMALL, WHITE, (WIDTH-242, 108))

        draw_text(screen, "WASD / ARROWS: DRIVE   SPACE: NITRO   P: PAUSE   R: RESTART",
                  SMALL, WHITE, (WIDTH//2, HEIGHT-27), center=True)

        # Position based on relative race distance.
        rank = 1 + sum(1 for r in self.riders if r.distance < 0)
        draw_text(screen, f"POSITION  {min(rank, AI_COUNT+1)}/{AI_COUNT+1}",
                  FONT, YELLOW, (WIDTH//2, 25), center=True)

    def draw(self):
        self.draw_road()
        self.draw_riders()
        motorcycle(screen, WIDTH//2 + int(self.player_x), PLAYER_Y, CYAN, 1.35,
                   -8 if self.player_x < -10 else 8 if self.player_x > 10 else 0)
        self.draw_hud()

        if self.countdown > 0 and self.state == "race":
            draw_text(screen, str(max(1, math.ceil(self.countdown))), BIG, YELLOW,
                      (WIDTH//2, HEIGHT//2-40), center=True)
        if self.message_timer > 0 and self.countdown <= 0:
            draw_text(screen, self.message, TITLE, YELLOW, (WIDTH//2, 175), center=True)
        if self.flash > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 35, 35, 45))
            screen.blit(overlay, (0, 0))

    def overlay(self, title, subtitle, lines):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((3, 7, 14, 205))
        screen.blit(shade, (0, 0))
        draw_text(screen, title, BIG, CYAN, (WIDTH//2, 185), center=True)
        draw_text(screen, subtitle, FONT, WHITE, (WIDTH//2, 250), center=True)
        for i, line in enumerate(lines):
            draw_text(screen, line, SMALL, (220, 230, 240), (WIDTH//2, 315+i*30), center=True)

def main():
    game = Game()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000, .04)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_RETURN:
                    if game.state in ("menu", "finish"):
                        game.reset()
                        game.state = "race"
                elif event.key == pygame.K_r:
                    game.reset()
                    game.state = "race"
                elif event.key == pygame.K_p:
                    if game.state == "race":
                        game.state = "pause"
                    elif game.state == "pause":
                        game.state = "race"

        keys = pygame.key.get_pressed()
        game.update(dt, keys)
        if game.state == "menu":
            game.draw_road()
            game.overlay("MN24 AI MOTOR RACING",
                         "MOTORCYCLE GRAND PRIX",
                         ["Press ENTER to start",
                          "Race against 5 AI riders across 3 laps",
                          "W / UP accelerate   S / DOWN brake",
                          "A / LEFT and D / RIGHT steer   SPACE nitro",
                          "P pause   R restart   ESC quit"])
        elif game.state == "pause":
            game.draw()
            game.overlay("PAUSED", "Race suspended",
                         ["Press P to continue", "Press R to restart", "ESC to quit"])
        elif game.state == "finish":
            game.draw()
            game.overlay("RACE FINISHED",
                         f"Final score: {game.score}   Time: {game.elapsed:.1f}s",
                         ["Press ENTER to race again", "Press ESC to quit"])
        else:
            game.draw()
        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
