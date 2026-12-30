import os
import pygame

GRID_WIDTH = 10
GRID_HEIGHT = 6
CELL_SIZE = 64
GRID_ORIGIN = (100, 100)
ASSET_DIR = "assets"

FREE_FILL = (48, 48, 52)
FREE_BORDER = (95, 95, 100)
OCCUPIED_FILL = (70, 40, 40)
OCCUPIED_BORDER = (160, 90, 90)


# --- Item base ------------------------------------------------------------

class Item:
    def __init__(self, name, shape, colour, texture=None,
                 stackable=False, max_stack=1):
        self.name = name
        self.shape = list(shape)
        self.colour = colour
        self.texture = texture
        self.stackable = stackable
        self.max_stack = max_stack
        self.quantity = 1
        self.equipped = False
        self.rotation = 0
        self._image = None

    def rotate(self):
        height = max(y for _, y in self.shape) + 1
        self.shape = [(height - 1 - y, x) for x, y in self.shape]
        self.rotation = (self.rotation + 1) % 4

    def image(self):
        if self._image is None and self.texture:
            path = os.path.join(ASSET_DIR, self.texture)
            if os.path.isfile(path):
                self._image = pygame.image.load(path).convert_alpha()
        return self._image

    def actions(self):
        return []

    def examine(self):
        print(f"{self.name}: {self.quantity}/{self.max_stack}")


# --- Weapon ---------------------------------------------------------------

class Weapon(Item):
    def __init__(self, name, shape, colour, texture=None,
                 magazine_size=12, ammo=12, slot="small"):
        super().__init__(name, shape, colour, texture)
        self.max_stack = magazine_size
        self.quantity = ammo
        self.slot = slot
        self._inventory = None

    def actions(self):
        return [
            (f"Reload ({self.quantity}/{self.max_stack})", self.reload),
            ("Unequip" if self.equipped else "Equip", self.toggle_equip),
            ("Examine", self.examine),
        ]

    def reload(self):
        self.quantity = self.max_stack
        print(f"{self.name}: reloaded to {self.quantity}")

    def toggle_equip(self):
        if self._inventory is None:
            self.equipped = not self.equipped
            print(f"{self.name}: equipped={self.equipped}")
            return
        if self.equipped:
            self.equipped = False
            print(f"{self.name}: unequipped")
        else:
            for other in self._inventory.equipped_items():
                if other is not self and getattr(other, "slot", None) == self.slot:
                    other.equipped = False
                    print(f"{other.name}: unequipped (slot '{self.slot}' taken)")
            self.equipped = True
            print(f"{self.name}: equipped (slot '{self.slot}')")

    def examine(self):
        print(f"{self.name}: {self.quantity}/{self.max_stack} rounds "
              f"[slot={self.slot}]")


# --- Consumable -----------------------------------------------------------

class Consumable(Item):
    def __init__(self, name, shape, colour, texture=None,
                 uses=1, use_label="Use", next_stage=None):
        super().__init__(name, shape, colour, texture)
        self.max_stack = uses
        self.quantity = uses
        self.use_label = use_label
        self.next_stage = next_stage

    def actions(self):
        acts = []
        if self.quantity > 0:
            acts.append((f"{self.use_label} All ({self.quantity})", self.use_all))
            if self.quantity > 1:
                acts.append((f"{self.use_label} Some", self.use_some))
        acts.append(("Examine", self.examine))
        return acts

    def use_all(self):
        amount = self.quantity
        self.quantity = 0
        print(f"{self.name}: used all {amount}")

    def use_some(self):
        amount = max(1, self.quantity // 2)
        self.quantity -= amount
        print(f"{self.name}: used {amount}, {self.quantity} left")

    def examine(self):
        print(f"{self.name}: {self.quantity}/{self.max_stack} remaining")


# --- Ammo -----------------------------------------------------------------

class Ammo(Item):
    def __init__(self, name, shape, colour, texture=None,
                 rounds=30, max_rounds=60):
        super().__init__(name, shape, colour, texture, stackable=True)
        self.max_stack = max_rounds
        self.quantity = rounds

    def actions(self):
        return [
            (f"Reload ({self.quantity}/{self.max_stack})", self.reload),
            ("Examine", self.examine),
        ]

    def reload(self):
        self.quantity = self.max_stack
        print(f"{self.name}: refilled to {self.quantity}")

    def examine(self):
        print(f"{self.name}: {self.quantity} rounds")


# --- Inventory ------------------------------------------------------------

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

    def find_free_spot(self, item):
        for y in range(self.height):
            for x in range(self.width):
                if self.can_place(item, x, y):
                    return x, y
        return None

    def place_item(self, item, x, y):
        if not self.can_place(item, x, y):
            print(f"[inventory] could not place {item.name} at "
                  f"({x},{y}) shape={item.shape}")
            return False
        entry = {"item": item, "x": x, "y": y}
        if hasattr(item, "_inventory"):
            item._inventory = self
        for gx, gy in self._cells(item, x, y):
            self._grid[gy][gx] = entry
        self.items.append(entry)
        return True

    def remove_item(self, placed_item):
        for gx, gy in self._cells(placed_item["item"],
                                   placed_item["x"], placed_item["y"]):
            self._grid[gy][gx] = None
        self.items.remove(placed_item)
        item = placed_item["item"]
        if hasattr(item, "_inventory"):
            item._inventory = None

    def item_at(self, gx, gy):
        if 0 <= gx < self.width and 0 <= gy < self.height:
            return self._grid[gy][gx]
        return None

    def sweep_consumed(self):
        for placed in self.items[:]:
            if placed["item"].quantity <= 0:
                self.remove_item(placed)
                print(f"Removed depleted: {placed['item'].name}")

    def equipped_items(self):
        return [p["item"] for p in self.items if p["item"].equipped]

    def spawn(self, item):
        spot = self.find_free_spot(item)
        if spot is None:
            print(f"[inventory] no room to spawn {item.name}")
            return False
        return self.place_item(item, *spot)


# --- Context menu ---------------------------------------------------------

class ContextMenu:
    FONT_SIZE = 18
    PADDING_X = 12
    PADDING_Y = 6
    ROW_H = 26
    BORDER = 1

    def __init__(self, pos, entries, font):
        self.entries = entries
        self.font = font
        self.hover = -1
        self.rects = []
        self.rect = self._layout(pos)

    def _layout(self, pos):
        width = max(self.font.size(lbl)[0] for lbl, _ in self.entries) \
                + self.PADDING_X * 2
        height = len(self.entries) * self.ROW_H + self.PADDING_Y * 2
        x, y = pos
        sw, sh = pygame.display.get_surface().get_size()
        if x + width > sw:
            x = sw - width
        if y + height > sh:
            y = sh - height
        return pygame.Rect(x, y, width, height)

    def _row_rects(self):
        return [
            pygame.Rect(self.rect.x + self.BORDER,
                        self.rect.y + self.PADDING_Y + i * self.ROW_H,
                        self.rect.width - 2 * self.BORDER,
                        self.ROW_H)
            for i in range(len(self.entries))
        ]

    def handle_motion(self, pos):
        self.rects = self._row_rects()
        self.hover = -1
        for i, r in enumerate(self.rects):
            if r.collidepoint(pos):
                self.hover = i
                break

    def handle_click(self, pos):
        if not self.rect.collidepoint(pos):
            return False
        self.rects = self._row_rects()
        for i, r in enumerate(self.rects):
            if r.collidepoint(pos):
                self.entries[i][1]()
                return True
        return True

    def draw(self, screen):
        pygame.draw.rect(screen, (30, 30, 30), self.rect)
        pygame.draw.rect(screen, (180, 180, 180), self.rect, self.BORDER)
        self.rects = self._row_rects()
        for i, (label, _) in enumerate(self.entries):
            r = self.rects[i]
            if i == self.hover:
                pygame.draw.rect(screen, (70, 70, 110), r)
            surf = self.font.render(label, True, (230, 230, 230))
            screen.blit(surf, (r.x + self.PADDING_X,
                               r.y + (self.ROW_H - surf.get_height()) // 2))


# --- Rendering ------------------------------------------------------------

def _item_bounds(placed_x, placed_y, shape):
    xs = [placed_x + dx for dx, _ in shape]
    ys = [placed_y + dy for _, dy in shape]
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def _rotated_shape(shape, turns):
    shape = list(shape)
    for _ in range(turns % 4):
        h = max(y for _, y in shape) + 1
        shape = [(h - 1 - y, x) for x, y in shape]
    return shape


def _rotated_image(item):
    img = item.image()
    if img is None:
        return None
    angle = -90 * (item.rotation % 4)
    return pygame.transform.rotate(img, angle)


def _draw_item(screen, item, gx, gy, start_x, start_y,
               border_colour=(20, 20, 20), border_width=2):
    bx, by, bw, bh = _item_bounds(gx, gy, item.shape)
    rect = pygame.Rect(
        start_x + bx * CELL_SIZE,
        start_y + by * CELL_SIZE,
        bw * CELL_SIZE,
        bh * CELL_SIZE)

    img = _rotated_image(item)
    if img is not None:
        scaled = pygame.transform.smoothscale(
            img, (rect.width - 4, rect.height - 4))
        screen.blit(scaled, (rect.x + 2, rect.y + 2))
    else:
        for dx, dy in item.shape:
            cell = pygame.Rect(
                start_x + (gx + dx) * CELL_SIZE,
                start_y + (gy + dy) * CELL_SIZE,
                CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(screen, item.colour, cell)

    pygame.draw.rect(screen, border_colour, rect, border_width)


def draw_inventory(screen, inventory, start_x, start_y):
    for y in range(inventory.height):
        for x in range(inventory.width):
            rect = pygame.Rect(start_x + x * CELL_SIZE,
                               start_y + y * CELL_SIZE,
                               CELL_SIZE, CELL_SIZE)
            occupied = inventory._grid[y][x] is not None
            fill = OCCUPIED_FILL if occupied else FREE_FILL
            border = OCCUPIED_BORDER if occupied else FREE_BORDER
            pygame.draw.rect(screen, fill, rect)
            pygame.draw.rect(screen, border, rect, 1)

    for placed in inventory.items:
        _draw_item(screen, placed["item"], placed["x"], placed["y"],
                   start_x, start_y)

    for y in range(inventory.height):
        for x in range(inventory.width):
            rect = pygame.Rect(start_x + x * CELL_SIZE,
                               start_y + y * CELL_SIZE,
                               CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(screen, (30, 30, 34), rect, 1)


def draw_held(screen, held_item, gx, gy, valid, inventory):
    border = (255, 255, 255) if valid else (220, 60, 60)
    _draw_item(screen, held_item, gx, gy,
               GRID_ORIGIN[0], GRID_ORIGIN[1],
               border_colour=border, border_width=2)

    if not valid:
        for dx, dy in held_item.shape:
            cx = gx + dx
            cy = gy + dy
            if not (0 <= cx < inventory.width and
                    0 <= cy < inventory.height):
                rect = pygame.Rect(
                    GRID_ORIGIN[0] + cx * CELL_SIZE,
                    GRID_ORIGIN[1] + cy * CELL_SIZE,
                    CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, (220, 60, 60), rect, 2)
                continue
            if inventory._grid[cy][cx] is not None:
                rect = pygame.Rect(
                    GRID_ORIGIN[0] + cx * CELL_SIZE,
                    GRID_ORIGIN[1] + cy * CELL_SIZE,
                    CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, (220, 60, 60), rect, 2)


# --- Item factories -------------------------------------------------------

def item_factories():
    return {
        "pistol": lambda: Weapon(
            "Pistol (Beretta 92F)",
            [(0, 0), (1, 0), (2, 0),
             (0, 1), (1, 1), (2, 1)],
            (180, 180, 190), texture="pistol.png",
            magazine_size=15, ammo=15, slot="small"),

        "revolver": lambda: Weapon(
            "Revolver",
            [(0, 0), (1, 0), (2, 0), (3, 0),
             (0, 1), (1, 1), (2, 1), (3, 1)],
            (160, 140, 120), texture="revolver.png",
            magazine_size=6, ammo=6, slot="small"),

        "shotgun": lambda: Weapon(
            "Shotgun",
            [(x, y) for y in range(2) for x in range(8)],
            (150, 150, 170), texture="shotgun.png",
            magazine_size=6, ammo=6, slot="large"),

        "rifle": lambda: Weapon(
            "Rifle",
            [(x, y) for y in range(2) for x in range(7)],
            (130, 130, 150), texture="rifle.png",
            magazine_size=10, ammo=10, slot="large"),

        "grenade": lambda: Consumable(
            "Grenade", [(0, 0), (0, 1)],
            (90, 140, 90), texture="grenade.png",
            uses=1, use_label="Throw"),

        "first_aid_kit": lambda: Consumable(
            "First Aid Kit",
            [(0, 0), (1, 0), (0, 1), (1, 1)],
            (190, 70, 70), texture="first_aid_kit.png",
            uses=1, use_label="Use"),

        "apple": lambda: Consumable(
            "Apple", [(0, 0)],
            (200, 60, 60), texture="apple.png",
            uses=2, use_label="Eat", next_stage="bitten_apple"),

        "bitten_apple": lambda: Consumable(
            "Bitten Apple", [(0, 0)],
            (200, 60, 60), texture="bitten_apple.png",
            uses=1, use_label="Eat"),

        "burger": lambda: Consumable(
            "Burger", [(0, 0)],
            (200, 140, 80), texture="burger.png",
            uses=2, use_label="Eat", next_stage="bitten_burger"),

        "bitten_burger": lambda: Consumable(
            "Bitten Burger", [(0, 0)],
            (200, 140, 80), texture="bitten_burger.png",
            uses=1, use_label="Eat"),

        "egg": lambda: Consumable(
            "Egg", [(0, 0)],
            (240, 230, 200), texture="egg.png",
            uses=1, use_label="Eat"),

        "soup_can": lambda: Consumable(
            "Soup Can", [(0, 0)],
            (180, 120, 60), texture="soup_can.png",
            uses=1, use_label="Eat"),

        "pop_can": lambda: Consumable(
            "Pop Can", [(0, 0)],
            (80, 140, 200), texture="pop_can.png",
            uses=1, use_label="Drink"),

        "9mm_ammo_box": lambda: Ammo(
            "9mm Ammo Box", [(0, 0), (1, 0)],
            (210, 170, 70), texture="9mm_ammo_box.png",
            rounds=50, max_rounds=50),

        "shotgun_ammo_box": lambda: Ammo(
            "Shotgun Ammo Box", [(0, 0), (1, 0)],
            (180, 120, 60), texture="shotgun_ammo_box.png",
            rounds=20, max_rounds=20),

        "rifle_ammo_box": lambda: Ammo(
            "Rifle Ammo Box", [(0, 0), (1, 0)],
            (120, 140, 180), texture="rifle_ammo_box.png",
            rounds=30, max_rounds=30),

        "key": lambda: Item("Small Key", [(0, 0)], (220, 200, 90),
                            texture="key.png"),

        "flashlight": lambda: Item(
            "Flashlight", [(0, 0), (0, 1)], (200, 200, 120),
            texture="flashlight.png"),
    }


# --- Action wrapping ------------------------------------------------------

def _wrap_actions(acts, placed, item, inventory, factories):
    wrapped = []
    use_some = getattr(item, "use_some", None)
    next_stage = getattr(item, "next_stage", None)

    for label, cb in acts:
        if use_some is not None and cb == use_some and next_stage:
            def make_swap(p=placed, it=item, f=cb, stage=next_stage):
                def _swap():
                    f()
                    if it.quantity <= 0:
                        return
                    factory = factories.get(stage)
                    if factory is None:
                        return
                    new_item = factory()
                    new_item.rotation = it.rotation
                    if it.rotation:
                        new_item.shape = _rotated_shape(
                            new_item.shape, it.rotation)
                    inventory.remove_item(p)
                    inventory.place_item(new_item, p["x"], p["y"])
                    print(f"{it.name} -> {new_item.name}")
                return _swap
            wrapped.append((label, make_swap()))
        else:
            wrapped.append((label, cb))
    return wrapped


# --- Main -----------------------------------------------------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    pygame.display.set_caption("Zomby - Inventory")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", ContextMenu.FONT_SIZE)

    factories = item_factories()
    inventory = Inventory(GRID_WIDTH, GRID_HEIGHT)

    layout = [
        ("pistol",         0, 0),   # 3x2 -> cols 0-2
        ("revolver",       3, 0),   # 4x2 -> cols 3-6
        ("rifle",          0, 2),   # 7x2 -> cols 0-6, rows 2-3
        ("apple",          8, 2),   # 1x1
        ("burger",         9, 2),   # 1x1
        ("grenade",        7, 2),   # 1x2 -> col 7, rows 2-3
        ("first_aid_kit",  8, 3),   # 2x2? no — see note; placed at 8,3
        ("9mm_ammo_box",   0, 4),   # 2x1 -> cols 0-1
        ("soup_can",       2, 4),
        ("pop_can",        3, 4),
        ("egg",            4, 4),
        ("key",            5, 4),
        ("flashlight",     6, 4),   # 1x2 -> col 6, rows 4-5
    ]
    for name, x, y in layout:
        if not inventory.place_item(factories[name](), x, y):
            print(f"WARNING: layout entry failed: {name} at ({x},{y})")

    held_item = None
    original_pos = None
    original_shape = None
    original_rotation = 0
    grab_offset = (0, 0)
    menu = None
    spawn_cycle = ["shotgun", "shotgun_ammo_box", "rifle_ammo_box"]
    spawn_index = 0

    running = True
    while running:
        mx, my = pygame.mouse.get_pos()
        gx = (mx - GRID_ORIGIN[0]) // CELL_SIZE
        gy = (my - GRID_ORIGIN[1]) // CELL_SIZE

        if held_item is not None:
            place_x = gx - grab_offset[0]
            place_y = gy - grab_offset[1]
        else:
            place_x = place_y = 0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if menu is not None:
                        menu = None
                    elif held_item is not None:
                        held_item.shape = original_shape
                        held_item.rotation = original_rotation
                        inventory.place_item(held_item, *original_pos)
                        held_item = None
                elif event.key == pygame.K_r:
                    if held_item is not None:
                        held_item.rotate()
                elif event.key == pygame.K_c:
                    equipped = inventory.equipped_items()
                    if equipped:
                        print("=== EQUIPPED ITEMS ===")
                        for it in equipped:
                            slot = getattr(it, "slot", "-")
                            print(f"  [{slot}] {it.name}: "
                                  f"{it.quantity}/{it.max_stack}")
                        print("======================")
                    else:
                        print("No items equipped.")
                elif event.key == pygame.K_n:
                    key = spawn_cycle[spawn_index % len(spawn_cycle)]
                    spawn_index += 1
                    item = factories[key]()
                    ok = inventory.spawn(item)
                    print(f"spawn {key}: {'ok' if ok else 'failed (no room)'}")

            elif event.type == pygame.MOUSEMOTION:
                if menu is not None:
                    menu.handle_motion(event.pos)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if menu is not None:
                    if event.button == 1:
                        consumed = menu.handle_click(event.pos)
                        if consumed and menu.hover >= 0:
                            menu = None
                    elif event.button == 3:
                        menu = None
                    continue

                if event.button == 1:
                    if held_item is not None:
                        if inventory.can_place(held_item, place_x, place_y):
                            inventory.place_item(held_item, place_x, place_y)
                        else:
                            spot = inventory.find_free_spot(held_item)
                            if spot is not None:
                                inventory.place_item(held_item, *spot)
                                print(f"{held_item.name}: auto-placed at {spot}")
                            else:
                                held_item.shape = original_shape
                                held_item.rotation = original_rotation
                                inventory.place_item(held_item, *original_pos)
                                print(f"{held_item.name}: no room, returned to origin")
                        held_item = None
                    else:
                        placed = inventory.item_at(gx, gy)
                        if placed is not None:
                            item = placed["item"]
                            held_item = item
                            original_pos = (placed["x"], placed["y"])
                            original_shape = item.shape.copy()
                            original_rotation = item.rotation
                            grab_offset = (gx - placed["x"],
                                           gy - placed["y"])
                            inventory.remove_item(placed)

                elif event.button == 3:
                    if held_item is None:
                        placed = inventory.item_at(gx, gy)
                        if placed is not None:
                            item = placed["item"]
                            acts = item.actions()
                            if acts:
                                wrapped = _wrap_actions(
                                    acts, placed, item, inventory, factories)
                                menu = ContextMenu(event.pos, wrapped, font)
                                menu.handle_motion(event.pos)

        inventory.sweep_consumed()

        screen.fill((25, 25, 25))
        draw_inventory(screen, inventory, *GRID_ORIGIN)

        if held_item is not None:
            valid = inventory.can_place(held_item, place_x, place_y)
            draw_held(screen, held_item, place_x, place_y, valid, inventory)

        if menu is not None:
            menu.draw(screen)

        hint = font.render(
            "R-click: menu | R: rotate | C: equipped | N: spawn | Esc: cancel",
            True, (140, 140, 140))
        screen.blit(hint, (100, 540))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()