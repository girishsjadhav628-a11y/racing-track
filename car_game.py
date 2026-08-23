import os
import random
import sys

import pygame

WIDTH, HEIGHT = 400, 600
FPS = 60

LANES = 4
ROAD_MARGIN = 10
ROAD_WIDTH = WIDTH - 2 * ROAD_MARGIN
LANE_WIDTH = ROAD_WIDTH / LANES

CAR_W, CAR_H = 40, 70
PLAYER_SPEED = 9

BASE_ENEMY_SPEED = 8.0
SPEED_INCREMENT = 0.5      
SCORE_PER_LEVEL = 6        
MAX_ENEMIES = 7

SCORE_TICK_FRAMES = 30     

GRASS = (34, 139, 34)
ROAD = (50, 50, 50)
LANE_LINE = (230, 230, 230)
EDGE_LINE = (240, 200, 40)
BLUE = (40, 110, 220)
BLUE_DARK = (20, 70, 160)
RED = (210, 40, 40)
RED_DARK = (150, 20, 20)
WHITE = (255, 255, 255)
BLACK = (10, 10, 10)
YELLOW = (250, 210, 60)
GRAY = (150, 150, 150)

HIGH_SCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

STATE_TITLE = "title"
STATE_PLAYING = "playing"
STATE_GAME_OVER = "game_over"

def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, "r") as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def save_high_score(value):
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            f.write(str(value))
    except OSError:
        pass  


def lane_center_x(lane_index):
    return ROAD_MARGIN + LANE_WIDTH * lane_index + LANE_WIDTH / 2


def draw_text(surface, text, size, color, center, bold=False):
    font = pygame.font.SysFont("arial", size, bold=bold)
    img = font.render(text, True, color)
    rect = img.get_rect(center=center)
    surface.blit(img, rect)


def draw_car(surface, x, y, body_color, dark_color):
    """Draw a simple stylized car (rectangle body + windows) centered at x,y."""
    rect = pygame.Rect(0, 0, CAR_W, CAR_H)
    rect.center = (x, y)
    pygame.draw.rect(surface, body_color, rect, border_radius=8)
    pygame.draw.rect(surface, dark_color, rect, width=3, border_radius=8)

    win_w = CAR_W - 14
    top_win = pygame.Rect(0, 0, win_w, 16)
    top_win.center = (x, y - CAR_H / 2 + 18)
    pygame.draw.rect(surface, (200, 230, 255), top_win, border_radius=3)

    bot_win = pygame.Rect(0, 0, win_w, 14)
    bot_win.center = (x, y + CAR_H / 2 - 16)
    pygame.draw.rect(surface, (200, 230, 255), bot_win, border_radius=3)

    # wheels
    wheel_w, wheel_h = 6, 16
    for dx in (-CAR_W / 2 - 1, CAR_W / 2 - wheel_w + 1):
        for dy in (-CAR_H / 2 + 10, CAR_H / 2 - wheel_h - 10):
            wheel = pygame.Rect(0, 0, wheel_w, wheel_h)
            wheel.topleft = (x + dx, y + dy)
            pygame.draw.rect(surface, BLACK, wheel, border_radius=2)


class Player:
    def __init__(self):
        self.x = lane_center_x(1)  # start inside the second lane
        self.y = HEIGHT - CAR_H / 2 - 20

    def rect(self):
        r = pygame.Rect(0, 0, CAR_W - 6, CAR_H - 6)  # slightly forgiving hitbox
        r.center = (self.x, self.y)
        return r

    def update(self, keys):
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.x -= PLAYER_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.x += PLAYER_SPEED
        min_x = ROAD_MARGIN + CAR_W / 2
        max_x = WIDTH - ROAD_MARGIN - CAR_W / 2
        self.x = max(min_x, min(max_x, self.x))

    def draw(self, surface):
        draw_car(surface, self.x, self.y, BLUE, BLUE_DARK)


class Enemy:
    def __init__(self, y=None, other_lanes=None):
        self.respawn(y=y, other_lanes=other_lanes)

    def respawn(self, y=None, other_lanes=None):
        choices = list(range(LANES))
        if other_lanes:
            # prefer a lane not already occupied near the top, if possible
            free = [c for c in choices if c not in other_lanes]
            if free:
                choices = free
        self.lane = random.choice(choices)
        self.x = lane_center_x(self.lane)
        if y is None:
            self.y = -CAR_H / 2 - random.randint(0, 300)
        else:
            self.y = y

    def rect(self):
        r = pygame.Rect(0, 0, CAR_W - 6, CAR_H - 6)
        r.center = (self.x, self.y)
        return r

    def update(self, speed):
        self.y += speed
        if self.y - CAR_H / 2 > HEIGHT:
            self.respawn()

    def draw(self, surface):
        draw_car(surface, self.x, self.y, RED, RED_DARK)

class Road:
    def __init__(self):
        self.scroll = 0.0
        self.dash_h = 24
        self.dash_gap = 18

    def update(self, speed):
        self.scroll = (self.scroll + speed) % (self.dash_h + self.dash_gap)

    def draw(self, surface):
        surface.fill(GRASS)
        road_rect = pygame.Rect(ROAD_MARGIN, 0, ROAD_WIDTH, HEIGHT)
        pygame.draw.rect(surface, ROAD, road_rect)

        # edge lines
        pygame.draw.rect(surface, EDGE_LINE, (ROAD_MARGIN - 4, 0, 4, HEIGHT))
        pygame.draw.rect(surface, EDGE_LINE, (ROAD_MARGIN + ROAD_WIDTH, 0, 4, HEIGHT))

        # dashed lane dividers
        for i in range(1, LANES):
            x = ROAD_MARGIN + LANE_WIDTH * i
            y = self.scroll - (self.dash_h + self.dash_gap)
            while y < HEIGHT:
                pygame.draw.rect(
                    surface, LANE_LINE, (x - 2, y, 4, self.dash_h)
                )
                y += self.dash_h + self.dash_gap


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Road Rally")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.high_score = load_high_score()
        self.state = STATE_TITLE
        self.road = Road()
        self.reset_game()

    def reset_game(self):
        self.player = Player()
        self.enemies = []
        occupied = []
        for i in range(MAX_ENEMIES):
            e = Enemy(y=-CAR_H / 2 - i * 170 - 60, other_lanes=occupied)
            occupied.append(e.lane)
            self.enemies.append(e)
        self.score = 0
        self.level = 1
        self.frame_count = 0
        self.enemy_speed = BASE_ENEMY_SPEED

    def current_enemy_speed(self):
        return BASE_ENEMY_SPEED + (self.level - 1) * SPEED_INCREMENT

    def update_playing(self, keys):
        self.player.update(keys)

        self.frame_count += 1
        if self.frame_count % SCORE_TICK_FRAMES == 0:
            self.score += 1
            new_level = 1 + self.score // SCORE_PER_LEVEL
            if new_level != self.level:
                self.level = new_level

        speed = self.current_enemy_speed()
        self.road.update(speed)

        occupied_top_lanes = [e.lane for e in self.enemies if e.y < 60]
        for e in self.enemies:
            prev_y = e.y
            e.update(speed)
            if e.y < prev_y:  
                pass

        player_rect = self.player.rect()
        for e in self.enemies:
            if player_rect.colliderect(e.rect()):
                self.end_game()
                break

    def end_game(self):
        self.state = STATE_GAME_OVER
        if self.score > self.high_score:
            self.high_score = self.score
            save_high_score(self.high_score)

    def draw_hud(self):
        draw_text(self.screen, f"Score: {self.score}", 20, WHITE, (70, 20))
        draw_text(self.screen, f"Level: {self.level}", 20, YELLOW, (WIDTH - 70, 20))
        draw_text(self.screen, f"High: {self.high_score}", 16, GRAY, (WIDTH / 2, 20))

    def draw_playing(self):
        self.road.draw(self.screen)
        for e in self.enemies:
            e.draw(self.screen)
        self.player.draw(self.screen)
        self.draw_hud()

    def draw_title(self):
        self.road.draw(self.screen)
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        draw_text(self.screen, "ROAD RALLY", 44, YELLOW, (WIDTH / 2, HEIGHT / 2 - 90), bold=True)
        draw_text(self.screen, "Dodge the traffic!", 18, WHITE, (WIDTH / 2, HEIGHT / 2 - 50))
        draw_text(self.screen, f"High Score: {self.high_score}", 22, WHITE, (WIDTH / 2, HEIGHT / 2))
        draw_text(self.screen, "Press SPACE / ENTER to start", 18, WHITE, (WIDTH / 2, HEIGHT / 2 + 60))
        draw_text(self.screen, "Arrows / A D to steer  -  ESC to quit", 14, GRAY, (WIDTH / 2, HEIGHT / 2 + 90))

    def draw_game_over(self):
        self.road.draw(self.screen)
        for e in self.enemies:
            e.draw(self.screen)
        self.player.draw(self.screen)

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))

        draw_text(self.screen, "GAME OVER", 42, RED, (WIDTH / 2, HEIGHT / 2 - 90), bold=True)
        draw_text(self.screen, f"Final Score: {self.score}", 22, WHITE, (WIDTH / 2, HEIGHT / 2 - 30))
        is_record = self.score >= self.high_score and self.score > 0
        hs_color = YELLOW if is_record else WHITE
        hs_text = "NEW HIGH SCORE!" if is_record else f"High Score: {self.high_score}"
        draw_text(self.screen, hs_text, 20, hs_color, (WIDTH / 2, HEIGHT / 2 + 5))
        draw_text(self.screen, "Press SPACE / ENTER to restart", 18, WHITE, (WIDTH / 2, HEIGHT / 2 + 60))
        draw_text(self.screen, "ESC to quit", 14, GRAY, (WIDTH / 2, HEIGHT / 2 + 90))

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                        if self.state in (STATE_TITLE, STATE_GAME_OVER):
                            self.reset_game()
                            self.state = STATE_PLAYING

            keys = pygame.key.get_pressed()

            if self.state == STATE_PLAYING:
                self.update_playing(keys)
                self.draw_playing()
            elif self.state == STATE_TITLE:
                self.draw_title()
            elif self.state == STATE_GAME_OVER:
                self.draw_game_over()

            pygame.display.flip()
            self.clock.tick(FPS)


def main():
    Game().run()


if __name__ == "__main__":
    main()
