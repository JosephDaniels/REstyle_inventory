import pygame

GRID_WIDTH = 10
GRID_HEIGHT = 6
CELL_SIZE = 64
GRID_ORIGIN = (100, 100)


class Item:
    def __init__(self, name, shape, colour):
        self.name = name
        self.shape = shape
        self.colour = colour

    def rotate(self):
        height = max(y for _, y in self.shape) + 1
        self.shape = [(height - 1 - y, x) for x, y in self.shape]

    def get_width(self):
        return max(x for x, _ in self.shape) + 1

    def get_height(self):
        return max(y for _, y in self.shape) + 1


class Inventory:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.items = []
        self._grid = [[None] * width for _ in range(height)]

    def _cells(self, item, x, y):
        return [(x + dx, y + dy) for dx, dy in item.shape]

    def can_place(self, item, x, y):
        for gx, gy in self._cells(item, x, y):
            if not (0 <= gx < self.width and 0 <= gy < self.height):
                return False
            if self._grid[gy][gx] is not None:
                return False
        return True

    def place_item(self, item, x, y):
        if not self.can_place(item, x, y):
            return False
        entry = {"item": item, "x": x, "y": y}
        for gx, gy in self._cells(item, x, y):
            self._grid[gy][gx] = entry
        self.items.append(entry)
        return True

    def remove_item(self, placed_item):
        for gx, gy in self._cells(placed_item["item"],
                                   placed_item["x"], placed_item["y"]):
            self._grid[gy][gx] = None
        self.items.remove(placed_item)


def draw_inventory(screen, inventory, start_x, start_y):
    for y in range(inventory.height):
        for x in range(inventory.width):
            rect = pygame.Rect(start_x + x * CELL_SIZE,
                               start_y + y * CELL_SIZE,
                               CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(screen, (45, 45, 45), rect)
            pygame.draw.rect(screen, (120, 120, 120), rect, 2)

    for placed in inventory.items:
        item = placed["item"]
        for dx, dy in item.shape:
            rect = pygame.Rect(
                start_x + (placed["x"] + dx) * CELL_SIZE,
                start_y + (placed["y"] + dy) * CELL_SIZE,
                CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(screen, item.colour, rect)
            pygame.draw.rect(screen, (20, 20, 20), rect, 2)


def main():
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    pygame.display.set_caption("Zomby - Inventory Test")
    clock = pygame.time.Clock()

    pistol = Item("Pistol", [(0, 0), (1, 0), (2, 0)], (180, 180, 190))
    shotgun = Item("Shotgun", [(0, 0), (1, 0), (2, 0), (3, 0)], (150, 150, 170))
    handgun_ammo = Item("Handgun Ammo", [(0, 0), (0, 1)], (210, 170, 70))
    herb = Item("Green Herb", [(0, 0)], (60, 180, 80))
    first_aid = Item("First Aid",
                     [(0, 0), (1, 0), (0, 1), (1, 1)], (190, 70, 70))

    inventory = Inventory(GRID_WIDTH, GRID_HEIGHT)
    inventory.place_item(pistol, 0, 0)
    inventory.place_item(shotgun, 2, 0)
    inventory.place_item(herb, 1, 0)
    inventory.place_item(first_aid, 4, 2)
    inventory.place_item(handgun_ammo, 7, 0)

    held_item = None
    original_pos = None
    original_shape = None

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                gx = (mx - GRID_ORIGIN[0]) // CELL_SIZE
                gy = (my - GRID_ORIGIN[1]) // CELL_SIZE

                if held_item is not None:
                    # Drop
                    if inventory.can_place(held_item, gx, gy):
                        inventory.place_item(held_item, gx, gy)
                    else:
                        held_item.shape = original_shape
                        inventory.place_item(held_item, *original_pos)
                    held_item = None
                else:
                    # Pick up
                    for placed in inventory.items[:]:
                        item = placed["item"]
                        if any(placed["x"] + dx == gx and
                               placed["y"] + dy == gy
                               for dx, dy in item.shape):
                            held_item = item
                            original_pos = (placed["x"], placed["y"])
                            original_shape = item.shape.copy()
                            inventory.remove_item(placed)
                            break

            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                if held_item is not None:
                    held_item.rotate()

        mx, my = pygame.mouse.get_pos()
        gx = (mx - GRID_ORIGIN[0]) // CELL_SIZE
        gy = (my - GRID_ORIGIN[1]) // CELL_SIZE

        screen.fill((25, 25, 25))
        draw_inventory(screen, inventory, *GRID_ORIGIN)

        if held_item is not None:
            valid = inventory.can_place(held_item, gx, gy)
            border = (255, 255, 255) if valid else (220, 60, 60)
            for dx, dy in held_item.shape:
                rect = pygame.Rect(
                    GRID_ORIGIN[0] + (gx + dx) * CELL_SIZE,
                    GRID_ORIGIN[1] + (gy + dy) * CELL_SIZE,
                    CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, held_item.colour, rect)
                pygame.draw.rect(screen, border, rect, 2)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()