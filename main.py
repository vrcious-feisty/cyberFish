import pygame
import random
import math

WIDTH, HEIGHT = 480, 480


class Fish:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.acceleration = 0.05
        self.slowdown_radius = 50
        self.speed = 1.5
        self.seek_speed = 10
        self.amplitude = 8
        self.frequency = 5
        self.phase_offset = 0.6
        self.color = (150, 229, 255)
        self.art = "><(((O>"
        self.font = pygame.font.SysFont("monospace", 28)
        self.char_width, self.char_height = self.font.size("M")
        self.width = self.char_width * len(self.art)
        self.height = self.char_height
        self.direction = 1
        self.state = "SWIMMING"
        self.eating_start = None
        self.eating_duration = 300
        self.eating_interval = 100
        self.target_food = None
        self.eaten_count = 0
        self.choose_target()

        self.wander_angle = random.uniform(-math.pi, math.pi)
        self.wander_strength = 0.06
        self.wander_speed = 0.6
        self.wall_margin = 40

        self.detection_radius = 140

        self.last_bubble_time = pygame.time.get_ticks()
        self.bubble_interval = random.randint(800, 2500)

        self.hunger = 50.0
        self.hunger_rate = 0.5
        self.food_nutrition = 5
        self.hunger_threshold = 20

        self.energy = 100.0

        self.wander_energy_cost = 0.1
        self.seek_energy_cost = 0.5
        self.energy_recovery = 1.0

        self.rest_threshold = 20
        self.recovery_threshold = 80

        self.sleep_x = WIDTH / 2 - self.width / 2
        self.sleep_y = HEIGHT - self.height - 30

        self.sleep_recovery = 2.0
        self.sleep_amplitude = 1.5

    def clamp_target(self, x, y):
        return (max(0, min(x, WIDTH - self.width)),
                max(self.amplitude, min(y, HEIGHT - self.height - self.amplitude)))

    def choose_target(self):
        self.target_x, self.target_y = self.clamp_target(
            random.uniform(0, WIDTH - self.width),
            random.uniform(0, HEIGHT - self.height))

    def wave(self, index):
        t = pygame.time.get_ticks() / 1000

        amplitude = (
            self.sleep_amplitude
            if self.state == "SLEEPING"
            else self.amplitude
        )

        return amplitude * math.sin(
            t * self.frequency
            + index * self.phase_offset * self.direction
        )

    def get_mouth_offset(self, direction=None):
        direction = self.direction if direction is None else direction
        index = len(self.art) - 1 if direction == 1 else 0
        # 波动只用于绘制和实际碰撞；追踪使用稳定的平均嘴巴位置。
        return (index + 0.5) * self.char_width, self.char_height / 2

    def get_mouth_position(self):
        ox, oy = self.get_mouth_offset()
        index = len(self.art) - 1 if self.direction == 1 else 0
        return self.x + ox, self.y + oy + self.wave(index)

    def is_eating(self):
        return self.state == "EATING"

    def request_turn(self, new_direction):
        if self.is_eating() or new_direction == self.direction:
            return
        self.direction = new_direction
        self.vx = 0.0

    def detect_food(self, foods):

        if self.hunger < self.hunger_threshold:
            self.target_food = None
            return

        # 保留已经发现的食物目标
        if self.target_food in foods:
            return

        detection_radius = self.detection_radius * (
                0.5 + self.hunger / 100
        )

        self.target_food = None

        mx, my = self.get_mouth_position()

        # 筛选感知范围内的食物
        visible_foods = [
            food for food in foods
            if math.hypot(
                food.x - mx,
                food.y - my
            ) <= detection_radius
        ]

        # 如果发现食物，选择最近的一份
        if visible_foods:
            self.target_food = min(
                visible_foods,
                key=lambda food: math.hypot(
                    food.x - mx,
                    food.y - my
                )
            )

    def metabolism(self, dt):
        self.hunger = min(
            100,
            self.hunger + self.hunger_rate * dt
        )

    def seek_food(self):
        food = self.target_food
        if food is None:
            return
        # 先选择几何上可达的进食姿势，再决定游过去的方向。
        options = []
        for direction in (self.direction, -self.direction):
            ox, oy = self.get_mouth_offset(direction)
            tx, ty = self.clamp_target(food.x - ox, food.y - oy)
            residual = food.x - (tx + ox)
            if abs(residual) <= 12 and residual * direction >= -7:
                travel_direction = 1 if tx > self.x else -1
                turns = (travel_direction != self.direction) + (travel_direction != direction) if abs(tx - self.x) > 0.5 else (direction != self.direction)
                cost = math.hypot(tx - self.x, ty - self.y) + 25 * turns + 3 * abs(residual)
                options.append((cost, direction, tx, ty))
        if not options:
            return
        _, direction, tx, ty = min(options)
        if abs(tx - self.x) > 0.5:
            travel_direction = 1 if tx > self.x else -1
            if travel_direction != self.direction:
                self.request_turn(travel_direction)
        elif direction != self.direction:
            self.request_turn(direction)
        self.target_x, self.target_y = tx, ty

    def swim(self):
        dx, dy = self.target_x - self.x, self.target_y - self.y
        distance = math.hypot(dx, dy)
        if distance < 0.5:
            self.vx = self.vy = 0.0
            if self.target_food is None:
                self.choose_target()
            return
        if self.target_food is None and dx * self.direction < -0.5:
            self.request_turn(-self.direction)
        desired_speed = self.seek_speed * min(distance / self.slowdown_radius, 1)
        target_vx = dx / distance * desired_speed
        target_vy = dy / distance * desired_speed
        self.vx += (target_vx - self.vx) * self.acceleration
        self.vy += (target_vy - self.vy) * self.acceleration
        if self.vx * self.direction < 0 or dx * self.direction <= 0:
            self.vx = 0.0
        # 避免惯性越过目标，防止在目标附近反复转向。
        if abs(self.vx) > abs(dx):
            self.vx = dx if dx * self.direction >= 0 else 0.0
        if self.vy * dy > 0 and abs(self.vy) > abs(dy):
            self.vy = dy
        self.x, self.y = self.clamp_target(self.x + self.vx, self.y + self.vy)

    def eat(self, foods):
        if self.is_eating() or self.target_food not in foods:
            return
        mx, my = self.get_mouth_position()
        food = self.target_food
        if math.hypot(food.x - mx, food.y - my) <= 15 and (food.x - mx) * self.direction >= -8:
            foods.remove(food)
            self.target_food = None

            self.state = "EATING"
            self.eating_start = pygame.time.get_ticks()
            self.vx = self.vy = 0.0

            self.eaten_count += 1
            self.hunger = max(
                0,
                self.hunger - self.food_nutrition
            )

    def update(self, foods,is_night):

        if self.is_eating():
            if pygame.time.get_ticks() - self.eating_start < self.eating_duration:
                return

            self.eating_start = None
            self.state = "WANDERING"

        if is_night:
            self.target_food = None

            if self.state == "SLEEPING":
                self.sleep()
                return

            distance = math.hypot(
                self.sleep_x - self.x,
                self.sleep_y - self.y
            )

            if distance < 5:
                self.state = "SLEEPING"
                self.sleep()
            else:
                self.state = "GOING_TO_SLEEP"
                self.target_x = self.sleep_x
                self.target_y = self.sleep_y
                self.swim()

            return

        elif self.state in ("SLEEPING", "GOING_TO_SLEEP"):
            self.state = "WANDERING"

        if self.state == "RESTING":
            if self.energy < self.recovery_threshold:
                self.rest()
                return

            self.state = "WANDERING"

        if self.energy <= self.rest_threshold:
            self.state = "RESTING"
            self.rest()
            return

        self.detect_food(foods)

        if self.target_food:
            self.state = "SEEKING"

            self.eat(foods)

            if self.is_eating():
                return

            self.seek_food()
            self.swim()
            self.eat(foods)

        else:
            self.state = "WANDERING"
            self.wander()




    def animate_mouth(self, art):
        if self.is_eating() and ((pygame.time.get_ticks() - self.eating_start) // self.eating_interval) % 2 == 0:
            return art[:-1] + "<"
        return art

    def draw(self, screen):
        art = self.animate_mouth(self.art)

        if self.state == "SLEEPING":
            art = art.replace("O", "-")

        if self.direction == -1:
            art = art[::-1].translate(str.maketrans("><()", "<>)("))
        for i, char in enumerate(art):
            image = self.font.render(char, True, self.color)
            x = self.x + i * self.char_width
            screen.blit(image, (round(x), round(self.y + self.wave(i))))

    def wander(self):

        # 持续微调运动方向
        self.wander_angle += random.uniform(
            -self.wander_strength,
            self.wander_strength
        )

        # 将角度转换为速度向量
        target_vx = math.cos(self.wander_angle) * self.wander_speed
        target_vy = math.sin(self.wander_angle) * self.wander_speed

        # 提前避开鱼缸边界
        if self.x < self.wall_margin:
            target_vx += 1.5

        elif self.x > WIDTH - self.width - self.wall_margin:
            target_vx -= 1.5

        if self.y < self.wall_margin:
            target_vy += 1.5

        elif self.y > HEIGHT - self.height - self.wall_margin:
            target_vy -= 1.5

        # 限制合成后的目标速度
        speed = math.hypot(target_vx, target_vy)

        if speed > self.wander_speed:
            target_vx *= self.wander_speed / speed
            target_vy *= self.wander_speed / speed

        # 瞬间转身
        if target_vx * self.direction < -0.1:
            self.request_turn(-self.direction)

        # 平滑调整速度
        self.vx += (target_vx - self.vx) * self.acceleration
        self.vy += (target_vy - self.vy) * self.acceleration

        # 禁止后退游动
        if self.vx * self.direction < 0:
            self.vx = 0.0

        # 更新坐标
        self.x, self.y = self.clamp_target(
            self.x + self.vx,
            self.y + self.vy
        )

        # 同步角度，避免持续朝墙壁游动
        if math.hypot(self.vx, self.vy) > 0.1:
            self.wander_angle = math.atan2(self.vy, self.vx)

    def blow_bubble(self, bubbles):
        if self.is_eating():
            return

        now = pygame.time.get_ticks()

        if now - self.last_bubble_time >= self.bubble_interval:
            mx, my = self.get_mouth_position()

            for _ in range(random.randint(1, 2)):
                bubbles.append(Bubble(
                    mx + random.uniform(-5, 5),
                    my + random.uniform(-5, 5),
                    sleeping = self.state == "SLEEPING"
                ))

            self.last_bubble_time = now
            self.bubble_interval = random.randint(4000, 6000)

    def update_energy(self, dt):

        if self.state == "WANDERING":
            self.energy -= self.wander_energy_cost * dt

        elif self.state == "SEEKING":
            self.energy -= self.seek_energy_cost * dt

        elif self.state == "RESTING":
            self.energy += self.energy_recovery * dt

        elif self.state == "SLEEPING":
            self.energy += self.sleep_recovery * dt

        self.energy = max(0, min(100, self.energy))

    def rest(self):
        self.vx = 0.0
        self.vy = 0.0
        self.target_food = None

    def sleep(self):
        self.target_food = None
        self.vx = 0.0
        self.vy = 0.0





class DayNightCycle:
    def __init__(self):
        self.day_duration = 30
        self.time = 0

    def update(self, dt):
        self.time = (
                            self.time + dt
                    ) % self.day_duration

    def is_night(self):
        return self.time >= self.day_duration * 0.8


class Food:
    def __init__(self, x, y):


        self.foodSize = ["*",".","°"]

        self.radius = 1
        self.settled = False

        self.speed = 0.3
        self.color = (255, 200, 100)
        self.font = pygame.font.SysFont("monospace", 20)

        foodShape = random.randint(0, len(self.foodSize) - 1)
        self.image = self.font.render(self.foodSize[foodShape], True, self.color)
        self.x = max(0, min(x, WIDTH))
        self.y = max(0, min(y, HEIGHT - self.image.get_height() / 2))

    def update(self, current, foods):

        bottom = HEIGHT - self.radius

        if not self.settled:
            self.x += current * 0.5

        self.x = max(
            self.radius,
            min(self.x, WIDTH - self.radius)
        )

        next_y = min(self.y + self.speed, bottom)

        for other in foods:

            if other is self:
                continue

            dx = self.x - other.x
            min_distance = self.radius + other.radius

            if abs(dx) < min_distance and other.y > self.y:
                gap = math.sqrt(
                    min_distance ** 2 - dx ** 2
                )

                next_y = min(
                    next_y,
                    max(self.y, other.y - gap)
                )

        self.settled = next_y <= self.y
        self.y = next_y

    def draw(self, screen):
        screen.blit(self.image, self.image.get_rect(center=(round(self.x), round(self.y))))



class Bubble:
    def __init__(self, x, y,sleeping=False):
        self.x = x
        self.y = y

        self.speed = random.uniform(0.4, 0.9)

        if sleeping:
            self.art = random.choice(["z", "Z"])
        else:
            self.art = random.choice(["°", "o", "O"])


        self.color = (100, 180, 210)
        self.font = pygame.font.SysFont("monospace", 28)

        self.amplitude = 5
        self.frequency = 2
        self.phase = random.uniform(0, 2 * math.pi)

        self.birth_time = pygame.time.get_ticks()
        self.lifetime = 4000

    def update(self, current):
        self.y -= self.speed
        self.x += current

    def draw(self, screen):
        t = pygame.time.get_ticks() / 1000

        offset_x = self.amplitude * math.sin(
            t * self.frequency + self.phase
        )

        image = self.font.render(
            self.art, True, self.color
        )

        rect = image.get_rect(center=(
            round(self.x + offset_x),
            round(self.y)
        ))

        screen.blit(image, rect)

    def is_dead(self):

        return self.y < -self.font.get_height() / 2

class Seaweed:
    def __init__(self, x):
        self.x = x
        self.y = HEIGHT - 5

        self.length = random.randint(4, 10)
        self.spacing = 13

        self.color = (50, 180, 90)
        self.font = pygame.font.SysFont("monospace", 19)

        self.amplitude = 2
        self.frequency = 1.5
        self.phase = random.uniform(0, 2 * math.pi)

    def draw(self, screen, current):
        t = pygame.time.get_ticks() / 1000

        for i in range(self.length):

            offset_x = i * self.amplitude * math.sin(
                t * self.frequency + i * 0.3 + self.phase
            )

            offset_x += i * current * 5

            char = "(" if i % 2 == 0 else ")"

            image = self.font.render(
                char, True, self.color
            )

            rect = image.get_rect(center=(
                round(self.x + offset_x),
                round(self.y - i * self.spacing)
            ))

            screen.blit(image, rect)

class WaterCurrent:
    def __init__(self):
        self.strength = 0.3
        self.frequency = 0.2

    def get_velocity(self):
        t = pygame.time.get_ticks() / 1000

        return self.strength * math.sin(
            t * self.frequency
        )

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Cyber Fish")
    clock = pygame.time.Clock()
    fish = Fish(160, 200)
    foods = []
    bubbles=[]
    day_night = DayNightCycle()
    running = True

    seaweeds = [
        Seaweed(70),
        Seaweed(100),
        Seaweed(150),
        Seaweed(220),
        Seaweed(380),
        Seaweed(410),
        Seaweed(450)
    ]

    water = WaterCurrent()

    while running:
        dt = clock.tick(60) / 1000

        fish.metabolism(dt)
        fish.update_energy(dt)


        current = water.get_velocity()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                x, y = event.pos

                for _ in range(random.randint(3, 10)):
                    offset_x = random.uniform(-60, 60)
                    offset_y = random.uniform(-40, 40)

                    foods.append(Food(
                        x + offset_x,
                        y + offset_y
                    ))
        for food in sorted(foods, key=lambda f: f.y, reverse=True):
            food.update(current, foods)

        day_night.update(dt)

        fish.update(foods, day_night.is_night())


        fish.blow_bubble(bubbles)

        for bubble in bubbles:

            bubble.update(current)

        bubbles = [
            bubble for bubble in bubbles
            if not bubble.is_dead()
        ]

        screen.fill((0, 0, 0))
        for seaweed in seaweeds:

            seaweed.draw(screen, current)

        for food in foods:
            food.draw(screen)

        for bubble in bubbles:
            bubble.draw(screen)
        fish.draw(screen)

        hunger_text = fish.font.render(
            f"Hunger: {fish.hunger:.1f}",
            True,
            (150, 150, 150)
        )

        energy_text = fish.font.render(
            f"Energy: {fish.energy:.1f}",
            True,
            (150, 150, 150)
        )

        screen.blit(energy_text, (10, 45))

        screen.blit(hunger_text, (10, 10))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
