"""Conker FX's Bad Fur Day made by Huguito
A small, self-contained 2D adventure made with Python's standard-library Tkinter Canvas.

Controls
--------
A / D or Left / Right : walk
Space                  : jump (stream area)
E                      : talk / advance dialogue / interact / swing frying pan
Mouse                  : click Birdy when standing close to him
Esc                    : pause / resume
R                      : restart

Run with: python zigzag_fx.py
"""

import math
import random
import time
import tkinter as tk

WIDTH = 960
HEIGHT = 600
GROUND_Y = 458
FPS_MS = 16


class ZigzagFX:
    def __init__(self, root):
        self.root = root
        self.root.title("Conker FX: Python Fur Day!")
        self.root.resizable(True, True)
        self.root.minsize(640, 400)
        self.root.geometry(f"{WIDTH}x{HEIGHT}")
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#8bc9dd",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.view_w, self.view_h = WIDTH, HEIGHT
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.focus_set()
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

        self.keys = set()
        self.last_time = time.perf_counter()
        self.t = 0.0
        self.mode = "title"       # title, playing, paused, ending
        self.scene = "yard"       # yard, stream
        self.player = {"x": 115.0, "feet": float(GROUND_Y), "vy": 0.0,
                       "facing": 1, "grounded": True, "pan_timer": 0.0}
        self.camera_x = 0.0
        self.birdy_x = 635.0
        self.birdy_stage = "waiting"  # waiting, offer, sandwich, sleeping
        self.sandwich_timer = 0.0
        self.birdy_talked = False
        self.gargoyle_x = 1110.0
        self.gargoyle_state = "idle"  # idle, ready, hit, gone
        self.gargoyle_timer = 0.0
        self.dialogue = None
        self.dialogue_index = 0
        self.dialogue_kind = None
        self.hint = "Find Birdy near the old fence."
        self.hint_timer = 4.0
        self.transition_timer = 0.0
        self.water_phase = 0.0
        self.particles = []
        self.paused_from = "playing"
        self.rng = random.Random(12)

        self.logs = [(390.0, 92.0, 33.0), (720.0, 108.0, 39.0)]
        self.world_width = 1660.0

        self.root.bind("<KeyPress>", self.on_key_down)
        self.root.bind("<KeyRelease>", self.on_key_up)
        self.canvas.bind("<Button-1>", self.on_click)
        self.loop()

    # ------------------------------------------------------------------ input
    def on_key_down(self, event):
        key = event.keysym.lower()
        if key in self.keys:
            return
        self.keys.add(key)

        if key == "r":
            self.reset_game()
            return
        if key == "escape":
            if self.mode == "playing":
                self.paused_from = self.mode
                self.mode = "paused"
            elif self.mode == "paused":
                self.mode = "playing"
            elif self.mode in ("title", "ending"):
                self.root.destroy()
            return
        if key == "q" and self.mode == "paused":
            self.root.destroy()
            return
        if key in ("space", "e", "return"):
            if self.mode == "title" and key in ("space", "return", "e"):
                self.start_game()
            elif self.mode == "ending" and key in ("space", "return", "e"):
                self.reset_game()
                self.start_game()
            elif self.mode == "playing":
                if key == "space":
                    self.jump()
                elif key == "e":
                    self.interact()

    def on_key_up(self, event):
        self.keys.discard(event.keysym.lower())

    def on_resize(self, event):
        self.view_w = max(1, event.width)
        self.view_h = max(1, event.height)

    def on_click(self, event):
        # Convert resized-window coordinates back to the 960x600 game layout.
        mx = event.x * WIDTH / max(1, self.view_w)
        my = event.y * HEIGHT / max(1, self.view_h)
        if self.mode == "paused":
            if 360 <= mx <= 600 and 335 <= my <= 385:
                self.mode = "playing"
            elif 360 <= mx <= 600 and 400 <= my <= 450:
                self.root.destroy()
            return
        if self.mode == "title":
            self.start_game()
            return
        if self.mode != "playing":
            return
        event.x, event.y = mx, my
        # The dialogue panel can be clicked to advance, for either character.
        if self.dialogue is not None and event.y >= 478:
            self.interact()
            return
        if self.scene != "yard":
            return
        # Birdy is at a fixed screen location in the yard scene.
        if 560 <= event.x <= 715 and 205 <= event.y <= 475:
            if abs(self.player["x"] - self.birdy_x) < 125:
                self.interact()
            else:
                self.set_hint("Walk closer to Birdy first.")

    # --------------------------------------------------------------- game flow
    def reset_game(self):
        self.mode = "title"
        self.scene = "yard"
        self.player.update(x=115.0, feet=float(GROUND_Y), vy=0.0,
                           facing=1, grounded=True, pan_timer=0.0)
        self.camera_x = 0.0
        self.birdy_stage = "waiting"
        self.sandwich_timer = 0.0
        self.birdy_talked = False
        self.gargoyle_state = "idle"
        self.gargoyle_timer = 0.0
        self.dialogue = None
        self.dialogue_index = 0
        self.dialogue_kind = None
        self.hint = "Find Birdy near the old fence."
        self.hint_timer = 4.0
        self.transition_timer = 0.0
        self.particles.clear()
        self.keys.clear()

    def start_game(self):
        self.mode = "playing"
        self.set_hint("Find Birdy near the old fence. Walk with A / D or the arrow keys.", 5.5)

    def set_hint(self, message, duration=3.0):
        self.hint = message
        self.hint_timer = duration

    def start_dialogue(self, kind, lines):
        self.dialogue_kind = kind
        self.dialogue = lines
        self.dialogue_index = 0

    def interact(self):
        if self.mode != "playing":
            return
        if self.dialogue is not None:
            self.dialogue_index += 1
            if self.dialogue_index >= len(self.dialogue):
                finished = self.dialogue_kind
                self.dialogue = None
                self.dialogue_kind = None
                if finished == "birdy":
                    self.birdy_talked = True
                    self.birdy_stage = "offer"
                    self.set_hint("Birdy seems to be waiting for a snack. Press E to share your sandwich.", 5)
                elif finished == "gargoyle":
                    self.gargoyle_state = "ready"
                    self.set_hint("Press E again to give him a whack with the frying pan!", 5)
            return

        if self.scene == "yard":
            if abs(self.player["x"] - self.birdy_x) <= 112:
                if self.birdy_stage == "waiting":
                    self.start_dialogue("birdy", [
                        ("Birdy", "Uh! Who are you?"),
                        ("Conker", "Ouh. Hello..."),
                        ("Conker", "Can you help me?..."),
                        ("Conker", "I need to go home and go to bed, ..."),
                        ("Conker", "Because i don't feel very well at all."),
                        ("Birdy", "Errr... Home? No... no."),
                        ("Conker", "So you can't help me at all."),
                        ("Birdy", "Eh.. Actually yes I can...maybe... maybe..."),
                        ("Conker", "Okay. What's your name?"),
                        ("Birdy", "Birdy."),
                        ("Conker", "Beardy? But you don't have a beard."),
                        ("Birdy", "No! BIRDY!! I scare birdies!"),
                        ("Conker", "Okay Birdy... so, how can you help me?"),
                        ("Birdy", "Okay, press E and see what happens."),
                        ("Conker", "Okay, I will press E."),
                    ])
                elif self.birdy_stage == "offer":
                    self.birdy_stage = "sandwich"
                    self.sandwich_timer = 0.0
                    self.set_hint("A neatly wrapped sandwich is flying through the air...", 2.2)
                elif self.birdy_stage == "sleeping":
                    self.set_hint("Birdy is fast asleep. Sweet dreams, scarecrow... night-night.")
                elif self.birdy_stage == "sandwich":
                    self.set_hint("Just a moment... the sandwich is on its way!")
            else:
                self.set_hint("Birdy is by the fence. Get a little closer to talk.")
        else:
            if abs(self.player["x"] - self.gargoyle_x) <= 128:
                if self.gargoyle_state == "idle":
                    self.start_dialogue("gargoyle", [
                        ("Conker", "Ah, who is this guy?"),
                        ("Gargoyle", "If you think you're coming this way..."),
                        ("Gargoyle", "You can think again."),
                        ("Conker", "Oh! You're a real chamber... I just wanna get past, please... ??"),
                        ("Gargoyle", "No! I don't think so. I've only just got comfy."),
                        ("Gargoyle", "Have you ever sat on a piece of gothic architecture for two hundred years?"),
                        ("Gargoyle", "It's hurts too much you know..."),
                        ("Gargoyle", "Throught it was about time to move onto a bridge, say, and I'm not moving now."),
                        ("Conker", "Isn't it a little early in the day to start talking about gothic architecture?"),
                        ("Gargoyle", "Well, if you care to come a bit closer, we can discuss things of another nature."),
                    ])
                elif self.gargoyle_state == "ready":
                    self.gargoyle_state = "hit"
                    self.gargoyle_timer = 0.0
                    self.player["pan_timer"] = 0.42
                    self.set_hint("BONK!", 1.1)
                elif self.gargoyle_state == "hit":
                    self.set_hint("The gargoyle is still tumbling...")
                else:
                    self.set_hint("The way to the cave is clear!")
            else:
                self.set_hint("Nothing to interact with here. Keep following the stream.")

    def jump(self):
        if self.mode == "playing" and self.scene == "stream" and self.player["grounded"]:
            self.player["vy"] = -16.0
            self.player["grounded"] = False

    # ---------------------------------------------------------------- movement
    def update(self, dt):
        self.t += dt
        self.water_phase += dt * 3.0
        if self.hint_timer > 0:
            self.hint_timer -= dt
        if self.transition_timer > 0:
            self.transition_timer -= dt

        if self.mode != "playing":
            return

        if self.dialogue is None and self.birdy_stage != "sandwich":
            direction = 0
            if "left" in self.keys or "a" in self.keys:
                direction -= 1
            if "right" in self.keys or "d" in self.keys:
                direction += 1
            if direction:
                self.player["facing"] = direction
                speed = 4.25 if self.scene == "yard" else 4.6
                proposed = self.player["x"] + direction * speed
                if self.scene == "yard":
                    self.player["x"] = max(28, min(930, proposed))
                else:
                    proposed = max(25, min(self.world_width - 20, proposed))
                    if not self.blocked_by_log(proposed):
                        # The gargoyle blocks the trail until the pan gag is complete.
                        if self.gargoyle_state != "gone" and proposed > self.gargoyle_x - 60:
                            proposed = min(proposed, self.gargoyle_x - 60)
                        self.player["x"] = proposed

        if self.scene == "stream":
            self.player["vy"] += 1.28
            self.player["feet"] += self.player["vy"]
            if self.player["feet"] >= GROUND_Y:
                self.player["feet"] = float(GROUND_Y)
                self.player["vy"] = 0.0
                self.player["grounded"] = True
            self.camera_x = max(0.0, min(self.world_width - WIDTH,
                                         self.player["x"] - WIDTH * 0.43))

        if self.birdy_stage == "sandwich":
            self.sandwich_timer += dt
            if self.sandwich_timer >= 0.95:
                self.birdy_stage = "sleeping"
                self.set_hint("Birdy has fallen asleep! Follow the path to the stream.", 5)
                self.spawn_dust(self.birdy_x, GROUND_Y - 4, 8)

        if self.player["pan_timer"] > 0:
            self.player["pan_timer"] = max(0.0, self.player["pan_timer"] - dt)

        if self.gargoyle_state == "hit":
            self.gargoyle_timer += dt
            if self.gargoyle_timer > 1.05:
                self.gargoyle_state = "gone"
                self.spawn_dust(self.gargoyle_x, GROUND_Y - 4, 18)
                self.set_hint("The gargoyle has vanished! Head right and enter the cave.", 5)

        self.update_particles(dt)

        if self.scene == "yard" and self.player["x"] >= 910:
            if self.birdy_stage == "sleeping":
                self.scene = "stream"
                self.player["x"] = 70.0
                self.player["feet"] = float(GROUND_Y)
                self.player["vy"] = 0.0
                self.camera_x = 0.0
                self.transition_timer = 1.7
                self.set_hint("THE STREAM — jump over both fallen logs with SPACE.", 5)
            else:
                self.player["x"] = 908.0
                self.set_hint("Birdy needs that sandwich before you leave!")

        if self.scene == "stream" and self.player["x"] > 1570 and self.gargoyle_state == "gone":
            self.mode = "ending"

    def blocked_by_log(self, proposed_x):
        half_w = 18
        for x, width, height in self.logs:
            overlaps = proposed_x + half_w > x and proposed_x - half_w < x + width
            high_enough = self.player["feet"] <= GROUND_Y - height + 5
            if overlaps and not high_enough:
                if self.hint_timer <= 0.1:
                    self.set_hint("A fallen log! Jump with SPACE to clear it.", 1.7)
                return True
        return False

    def spawn_dust(self, x, y, amount):
        for _ in range(amount):
            self.particles.append({
                "x": x + self.rng.uniform(-20, 20),
                "y": y + self.rng.uniform(-5, 5),
                "vx": self.rng.uniform(-2.3, 2.3),
                "vy": self.rng.uniform(-3.0, -0.4),
                "life": self.rng.uniform(0.35, 0.85),
                "size": self.rng.uniform(3, 8),
            })

    def update_particles(self, dt):
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 5 * dt
            p["life"] -= dt
        self.particles = [p for p in self.particles if p["life"] > 0]

    # ---------------------------------------------------------------- drawing
    def draw(self):
        c = self.canvas
        c.delete("all")
        if self.mode == "title":
            self.draw_yard_background(0)
            self.draw_birdy(self.birdy_x, GROUND_Y, sleeping=False)
            self.draw_conker(205, GROUND_Y, 1, 0)
            self.draw_title_screen()
            return

        if self.scene == "yard":
            self.draw_yard_background(0)
            self.draw_birdy(self.birdy_x, GROUND_Y,
                            sleeping=self.birdy_stage == "sleeping")
            self.draw_conker(self.player["x"], self.player["feet"],
                             self.player["facing"], self.player["pan_timer"])
            if self.birdy_stage == "sandwich":
                p = min(1.0, self.sandwich_timer / 0.95)
                sx = self.player["x"] + (self.birdy_x - self.player["x"]) * p
                sy = GROUND_Y - 60 - math.sin(p * math.pi) * 45
                self.draw_sandwich(sx, sy)
            self.draw_yard_foreground()
        else:
            self.draw_stream_background(self.camera_x)
            for x, w, h in self.logs:
                self.draw_log(x - self.camera_x, GROUND_Y, w, h)
            if self.gargoyle_state != "gone":
                fall = 0
                if self.gargoyle_state == "hit":
                    fall = min(115, self.gargoyle_timer * self.gargoyle_timer * 105)
                self.draw_gargoyle(self.gargoyle_x - self.camera_x,
                                   GROUND_Y + fall,
                                   fallen=self.gargoyle_state == "hit")
                if self.gargoyle_state == "hit":
                    self.draw_speech(self.gargoyle_x - self.camera_x, GROUND_Y - 145,
                                     "Haha, a frying pan!! Oh ooh!", "#f5e6c7")
            self.draw_cave(self.world_width - 115 - self.camera_x, GROUND_Y)
            self.draw_conker(self.player["x"] - self.camera_x,
                             self.player["feet"], self.player["facing"],
                             self.player["pan_timer"])
            self.draw_stream_foreground(self.camera_x)

        self.draw_particles()
        self.draw_hud()
        if self.dialogue is not None:
            self.draw_dialogue()
        if self.transition_timer > 0:
            self.draw_transition()
        if self.mode == "paused":
            self.draw_pause_menu()
        elif self.mode == "ending":
            self.draw_ending()

    def draw_yard_background(self, camera):
        c = self.canvas
        # Soft evening sky and distant hills.
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#9bd4df", outline="")
        c.create_oval(735, 45, 820, 130, fill="#f7df9a", outline="")
        c.create_polygon(0, 315, 150, 210, 310, 320, 470, 205, 655, 320,
                         820, 220, 960, 315, 960, 470, 0, 470,
                         fill="#8aaf79", outline="")
        c.create_polygon(0, 350, 190, 280, 360, 360, 560, 275, 760, 365,
                         960, 290, 960, 470, 0, 470,
                         fill="#739b67", outline="")
        # Distant pines.
        self.draw_sun_shafts()
        for x in range(-35, WIDTH + 70, 105):
            self.draw_tree(x, 355 + (x % 3) * 5, scale=0.78, far=True)
        # Pond on the left, with a grassy bank.
        c.create_oval(-100, 343, 310, 514, fill="#4d9eae", outline="#376e63", width=4)
        c.create_oval(-70, 354, 280, 495, fill="#63b5c0", outline="")
        for i in range(5):
            x = 20 + i * 43 + math.sin(self.water_phase + i) * 7
            y = 400 + (i % 3) * 24
            c.create_arc(x, y, x + 55, y + 17, start=10, extent=155,
                         style="arc", outline="#b1e3d8", width=2)
        # Main ground.
        c.create_rectangle(0, GROUND_Y, WIDTH, HEIGHT, fill="#668d43", outline="")
        c.create_rectangle(0, GROUND_Y + 10, WIDTH, HEIGHT, fill="#4e743a", outline="")
        c.create_polygon(0, 445, 180, 431, 330, 448, 500, 436, 700, 448,
                         850, 432, 960, 444, 960, 475, 0, 475,
                         fill="#88a94c", outline="")
        # Far fence and little farmhouse.
        c.create_rectangle(785, 285, 900, 355, fill="#b5a17b", outline="#735b42", width=2)
        c.create_polygon(770, 289, 842, 235, 916, 289, fill="#795746", outline="#594235", width=3)
        c.create_rectangle(827, 312, 851, 355, fill="#604b38", outline="")
        c.create_rectangle(0, 385, WIDTH, 394, fill="#876643", outline="")
        for x in range(15, WIDTH, 72):
            c.create_rectangle(x, 370, x + 8, 420, fill="#9b7950", outline="#73583b")
        # Yard path.
        c.create_polygon(280, 458, 440, 438, 710, 438, 900, 458,
                         900, 475, 280, 475, fill="#b49b69", outline="")
        # A short signpost.
        c.create_rectangle(875, 385, 883, 458, fill="#725336", outline="")
        c.create_rectangle(840, 386, 920, 415, fill="#d0b77c", outline="#755b39", width=2)
        c.create_text(880, 400, text="STREAM →", fill="#4e4935",
                      font=("Arial", 9, "bold"))

    def draw_yard_foreground(self):
        c = self.canvas
        # Tufts, flowers, stones and little weeds.
        for x in (25, 310, 420, 520, 755, 940):
            self.draw_grass_tuft(x, 455)
        for x, y in ((350, 444), (390, 451), (748, 447), (920, 450)):
            c.create_oval(x, y, x + 10, y + 5, fill="#b3aa8a", outline="")
        for x, y, color in ((285, 431, "#f1d58a"), (470, 445, "#e6a5a0"),
                            (740, 430, "#f1d58a"), (940, 437, "#e6a5a0")):
            c.create_line(x + 4, y + 8, x + 4, y + 20, fill="#3f7442", width=2)
            c.create_oval(x, y, x + 8, y + 8, fill=color, outline="")

    def draw_stream_background(self, camera):
        c = self.canvas
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#a6d8dc", outline="")
        c.create_oval(760, 38, 835, 113, fill="#f5dc9b", outline="")
        # Rolling forest hills with subtle parallax.
        shift = camera * 0.18
        c.create_polygon(-100 - shift, 350, 90 - shift, 215, 260 - shift, 355,
                         445 - shift, 225, 630 - shift, 350, 820 - shift, 220,
                         1080 - shift, 360, 1080, 470, -100, 470,
                         fill="#7caa79", outline="")
        shift2 = camera * 0.34
        self.draw_sun_shafts()
        for x in range(-100, WIDTH + 150, 125):
            self.draw_tree(x - (shift2 % 125), 376, scale=0.9, far=True)
        # A winding stream behind the trail.
        c.create_polygon(-30, 315, 160, 340, 320, 315, 500, 350, 680, 320,
                         850, 345, 1010, 315, 1010, 488, -30, 488,
                         fill="#368fa6", outline="")
        c.create_polygon(-30, 345, 160, 370, 320, 342, 500, 376, 680, 347,
                         850, 372, 1010, 340, 1010, 485, -30, 485,
                         fill="#53b3bf", outline="")
        for i in range(13):
            x = (i * 91 - self.water_phase * 24) % 1030
            y = 390 + (i % 4) * 17
            c.create_arc(x, y, x + 48, y + 12, start=5, extent=160,
                         style="arc", outline="#b6e5d9", width=2)
        # Banks and trail.
        c.create_polygon(0, 420, 140, 405, 280, 421, 450, 405, 640, 420,
                         810, 405, 960, 420, 960, 480, 0, 480,
                         fill="#719748", outline="")
        c.create_rectangle(0, GROUND_Y, WIDTH, HEIGHT, fill="#587d3c", outline="")
        c.create_polygon(0, 447, 170, 435, 340, 448, 520, 433, 710, 447,
                         850, 435, 960, 446, 960, 480, 0, 480,
                         fill="#8aa84f", outline="")
        # Ferns and trees on the near bank.
        for x in (45, 280, 590, 870):
            self.draw_fern(x, 435)

    def draw_stream_foreground(self, camera):
        c = self.canvas
        for x in (90, 230, 540, 880):
            self.draw_grass_tuft(x, 456)
        # Pebbles at the edge of the water.
        for x in (130, 320, 505, 790):
            c.create_oval(x, 461, x + 16, 467, fill="#b4ae90", outline="")

    def draw_sun_shafts(self):
        """Stippled, layered sunbeams between the distant forest trees."""
        c = self.canvas
        # Tk Canvas stipple simulates soft volumetric light without external assets.
        beams = [(-25, 0, 105, 0, 275, 410), (185, 0, 270, 0, 420, 410),
                 (555, 0, 625, 0, 740, 410), (755, 0, 835, 0, 930, 410)]
        for x1, y1, x2, y2, x3, y3 in beams:
            c.create_polygon(x1, y1, x2, y2, x3, y3, x1 + 70, 410,
                             fill="#fff3c5", stipple="gray25", outline="")
        # Warm haze near the canopy line.
        c.create_rectangle(0, 175, WIDTH, 330, fill="#f8edc9",
                           stipple="gray50", outline="")

    def draw_tree(self, x, base, scale=1.0, far=False):
        c = self.canvas
        trunk_w = 17 * scale
        c.create_rectangle(x - trunk_w / 2, base - 80 * scale, x + trunk_w / 2,
                           base, fill="#79583b", outline="")
        green = "#537d59" if far else "#426f4b"
        c.create_oval(x - 43 * scale, base - 142 * scale,
                      x + 43 * scale, base - 62 * scale,
                      fill=green, outline="")
        c.create_oval(x - 30 * scale, base - 168 * scale,
                      x + 31 * scale, base - 92 * scale,
                      fill="#648e5e" if far else "#5a8554", outline="")

    def draw_grass_tuft(self, x, y):
        c = self.canvas
        c.create_line(x, y, x - 5, y - 12, fill="#365f37", width=2)
        c.create_line(x + 2, y, x + 4, y - 16, fill="#477640", width=2)
        c.create_line(x + 4, y, x + 12, y - 10, fill="#365f37", width=2)

    def draw_fern(self, x, y):
        c = self.canvas
        c.create_line(x, y, x, y - 26, fill="#315f38", width=3)
        for dy in (7, 14, 21):
            c.create_oval(x - 19, y - dy - 5, x - 1, y - dy + 3,
                          fill="#43824a", outline="")
            c.create_oval(x + 1, y - dy - 5, x + 19, y - dy + 3,
                          fill="#579452", outline="")

    def draw_log(self, x, ground, width, height):
        c = self.canvas
        if x + width < -20 or x > WIDTH + 20:
            return
        c.create_oval(x, ground - height, x + width, ground + 3,
                      fill="#725035", outline="#493a2b", width=3)
        c.create_rectangle(x + 8, ground - height + 7, x + width - 7,
                           ground - 5, fill="#986c43", outline="")
        c.create_line(x + 18, ground - height + 13, x + width - 20,
                      ground - height + 19, fill="#b78b59", width=3)
        c.create_oval(x + width - 25, ground - height + 4, x + width - 5,
                      ground - 8, fill="#d0a06a", outline="#60462f", width=2)
        c.create_oval(x + width - 20, ground - height + 9, x + width - 10,
                      ground - 13, outline="#946a42", width=1)

    # --------------------------------------------------------------- characters
    def draw_conker(self, x, feet, facing=1, pan_timer=0):
        c = self.canvas
        if x < -90 or x > WIDTH + 90:
            return
        # Drawing coordinates are mirrored around the squirrel's centre.
        def X(v):
            return x + v * facing
        top = feet - 78
        # Soft contact shadow anchors Conker to the ground.
        shadow_y = min(feet, GROUND_Y + 8)
        c.create_oval(x - 29, shadow_y - 5, x + 29, shadow_y + 3,
                      fill="#26382a", stipple="gray50", outline="")
        # Curled, bushy tail behind him.
        c.create_oval(min(X(-43), X(5)), top + 23, max(X(-43), X(5)), feet - 7,
                      fill="#b94c25", outline="#6e2e22", width=3)
        c.create_oval(min(X(-32), X(-2)), top + 35, max(X(-32), X(-2)), feet - 17,
                      fill="#e28a42", outline="#a24727", width=2)
        # Body and belly.
        c.create_oval(X(-18) - 4, feet - 52, X(18) + 4, feet - 7,
                      fill="#c75b2b", outline="#713421", width=2)
        c.create_oval(x - 12, feet - 43, x + 12, feet - 12,
                      fill="#f0d5a4", outline="")
        # Conker's new blue jacket, with collar, seams and small buttons.
        c.create_polygon(X(-20), feet - 51, X(20), feet - 51,
                         X(17), feet - 13, X(-17), feet - 13,
                         fill="#286cae", outline="#163e70", width=2)
        c.create_polygon(X(-8), feet - 51, X(0), feet - 43,
                         X(8), feet - 51, X(3), feet - 38,
                         X(-3), feet - 38,
                         fill="#8fc5e8", outline="#174c80", width=1)
        c.create_line(X(0), feet - 39, X(0), feet - 17,
                      fill="#173f70", width=2)
        for by in (feet - 34, feet - 25):
            c.create_oval(x - 2, by - 2, x + 2, by + 2,
                          fill="#f1d58b", outline="#173f70")
        # Legs and little shoes.
        c.create_line(X(-8), feet - 15, X(-12), feet - 3,
                      fill="#703b2d", width=5)
        c.create_line(X(9), feet - 15, X(12), feet - 3,
                      fill="#703b2d", width=5)
        c.create_oval(X(-19) - 3, feet - 7, X(-4) + 3, feet,
                      fill="#4f382d", outline="")
        c.create_oval(X(4) - 3, feet - 7, X(19) + 3, feet,
                      fill="#4f382d", outline="")
        # Head, ears and muzzle.
        c.create_oval(x - 23, top + 2, x + 23, top + 43,
                      fill="#d96b31", outline="#713421", width=2)
        c.create_oval(X(-17) - 5, top - 7, X(-3) + 3, top + 14,
                      fill="#d96b31", outline="#713421", width=2)
        c.create_oval(X(-14) - 2, top - 2, X(-6) + 2, top + 9,
                      fill="#efb2a0", outline="")
        c.create_oval(X(8) - 5, top - 7, X(22) + 3, top + 14,
                      fill="#d96b31", outline="#713421", width=2)
        c.create_oval(X(11) - 2, top - 2, X(19) + 2, top + 9,
                      fill="#efb2a0", outline="")
        c.create_oval(X(1) - 2, top + 22, X(28) + 2, top + 43,
                      fill="#f2d7b0", outline="#9d6542", width=1)
        c.create_oval(X(20) - 3, top + 26, X(25) + 1, top + 31,
                      fill="#3b2924", outline="")
        # Eye and eyebrow.
        c.create_oval(X(10) - 4, top + 13, X(10) + 4, top + 25,
                      fill="#fff4d8", outline="#51372b", width=1)
        c.create_oval(X(12) - 1, top + 17, X(12) + 3, top + 23,
                      fill="#201d1a", outline="")
        c.create_line(X(5), top + 10, X(15), top + 8,
                      fill="#713421", width=2)
        # Arm and frying pan.
        c.create_line(X(8), feet - 46, X(24), feet - 36,
                      fill="#d96b31", width=7, capstyle=tk.ROUND)
        if pan_timer > 0:
            angle = (1 - pan_timer / 0.42) * math.pi * 0.9
            hx = X(26 + math.cos(angle) * 11)
            hy = feet - 45 - math.sin(angle) * 17
            c.create_line(X(19), feet - 47, hx, hy, fill="#493f3a", width=5)
            c.create_oval(hx - 12, hy - 7, hx + 12, hy + 7,
                          fill="#777c7b", outline="#343b3b", width=2)
            c.create_arc(x - 38, top - 3, x + 56, feet - 16,
                         start=5 if facing > 0 else 175, extent=105,
                         style="arc", outline="#e7e0c8", width=3)
        else:
            c.create_line(X(18), feet - 45, X(31), feet - 37,
                          fill="#f0b277", width=5, capstyle=tk.ROUND)
        # Blue jacket cuffs.
        c.create_line(X(20), feet - 45, X(29), feet - 39,
                      fill="#174c80", width=7, capstyle=tk.ROUND)

    def draw_birdy(self, x, feet, sleeping=False):
        c = self.canvas
        # Contact shadow beneath the scarecrow.
        c.create_oval(x - 42, feet - 5, x + 42, feet + 4,
                      fill="#26382a", stipple="gray50", outline="")
        # Pole and crossbar.
        c.create_line(x, feet - 120, x, feet - 2, fill="#765136", width=8)
        c.create_line(x - 58, feet - 90, x + 58, feet - 90,
                      fill="#78553a", width=7)
        # Straw arms / sleeves.
        c.create_line(x - 48, feet - 87, x - 69, feet - 67,
                      fill="#c6a45d", width=9, capstyle=tk.ROUND)
        c.create_line(x + 48, feet - 87, x + 68, feet - 68,
                      fill="#c6a45d", width=9, capstyle=tk.ROUND)
        for side in (-1, 1):
            for j in range(4):
                xx = x + side * (60 + j * 3)
                yy = feet - 74 + j * 3
                c.create_line(xx, yy, xx + side * 8, yy - 9,
                              fill="#e0c27d", width=2)
        # Patchwork shirt.
        c.create_polygon(x - 33, feet - 99, x + 33, feet - 99,
                         x + 28, feet - 43, x - 29, feet - 43,
                         fill="#8d9b68", outline="#4c6245", width=2)
        c.create_polygon(x - 28, feet - 97, x - 3, feet - 95,
                         x - 10, feet - 68, x - 30, feet - 71,
                         fill="#b5a66d", outline="")
        c.create_polygon(x + 5, feet - 94, x + 29, feet - 93,
                         x + 26, feet - 73, x + 2, feet - 68,
                         fill="#9c7657", outline="")
        c.create_line(x - 5, feet - 96, x + 5, feet - 48,
                      fill="#5e704e", width=2)
        # Straw neck and head.
        c.create_rectangle(x - 7, feet - 112, x + 7, feet - 100,
                           fill="#b18a53", outline="")
        c.create_oval(x - 26, feet - 151, x + 26, feet - 105,
                      fill="#d9bd78", outline="#7b613d", width=2)
        # Straw tufts.
        for dx, dy in ((-23, -143), (-16, -155), (0, -158), (15, -153), (24, -140)):
            c.create_line(x + dx, feet + dy, x + dx * 1.25,
                          feet + dy - 13, fill="#e2c783", width=3)
        # Hat.
        c.create_oval(x - 34, feet - 157, x + 34, feet - 145,
                      fill="#66533e", outline="#3f3428", width=2)
        c.create_polygon(x - 22, feet - 151, x - 15, feet - 176,
                         x + 16, feet - 176, x + 24, feet - 151,
                         fill="#796348", outline="#493b2e", width=2)
        c.create_rectangle(x - 22, feet - 157, x + 23, feet - 151,
                           fill="#9a6946", outline="")
        # Face.
        if sleeping:
            c.create_line(x - 15, feet - 129, x - 7, feet - 127,
                          fill="#52432f", width=2)
            c.create_line(x + 7, feet - 127, x + 15, feet - 129,
                          fill="#52432f", width=2)
            c.create_text(x + 39, feet - 157, text="Zzz", fill="#f7f0cc",
                          font=("Arial", 15, "bold"))
        else:
            c.create_oval(x - 15, feet - 135, x - 7, feet - 127,
                          fill="#37342b", outline="")
            c.create_oval(x + 7, feet - 135, x + 15, feet - 127,
                          fill="#37342b", outline="")
            c.create_line(x - 8, feet - 116, x + 8, feet - 116,
                          fill="#76563a", width=2)
        # Straw feet.
        c.create_line(x - 7, feet - 5, x - 25, feet - 1,
                      fill="#d5b76f", width=5)
        c.create_line(x + 7, feet - 5, x + 25, feet - 1,
                      fill="#d5b76f", width=5)

    def draw_gargoyle(self, x, feet, fallen=False):
        c = self.canvas
        if x < -100 or x > WIDTH + 100:
            return
        lean = 1 if not fallen else -0.35
        c.create_oval(x - 47, feet - 5, x + 47, feet + 4,
                      fill="#1f302c", stipple="gray50", outline="")
        # Wings.
        c.create_polygon(x - 18, feet - 90, x - 78, feet - 137,
                         x - 67, feet - 83, x - 49, feet - 99,
                         x - 35, feet - 62, x - 11, feet - 74,
                         fill="#5d6670", outline="#303944", width=3)
        c.create_polygon(x + 18, feet - 90, x + 79, feet - 137,
                         x + 67, feet - 82, x + 49, feet - 99,
                         x + 35, feet - 62, x + 11, feet - 74,
                         fill="#737e87", outline="#303944", width=3)
        # Body and stone shoulders.
        c.create_oval(x - 30, feet - 105, x + 30, feet - 28,
                      fill="#818b91", outline="#39434a", width=3)
        c.create_oval(x - 42, feet - 94, x + 42, feet - 58,
                      fill="#717b83", outline="#39434a", width=2)
        # Head and horns.
        c.create_oval(x - 27, feet - 145, x + 27, feet - 99,
                      fill="#929a9d", outline="#39434a", width=3)
        c.create_polygon(x - 22, feet - 135, x - 39, feet - 163,
                         x - 10, feet - 145, fill="#6d777e", outline="#39434a", width=2)
        c.create_polygon(x + 22, feet - 135, x + 39, feet - 163,
                         x + 10, feet - 145, fill="#6d777e", outline="#39434a", width=2)
        # Face, glowing eyes, grumpy mouth.
        c.create_oval(x - 17, feet - 127, x - 7, feet - 117,
                      fill="#e5bd62", outline="#39312a")
        c.create_oval(x + 7, feet - 127, x + 17, feet - 117,
                      fill="#e5bd62", outline="#39312a")
        c.create_line(x - 12, feet - 108, x + 12, feet - 108,
                      fill="#30363a", width=3)
        # Claws and feet.
        c.create_line(x - 20, feet - 65, x - 34, feet - 40,
                      fill="#7b858b", width=9, capstyle=tk.ROUND)
        c.create_line(x + 20, feet - 65, x + 34, feet - 40,
                      fill="#7b858b", width=9, capstyle=tk.ROUND)
        c.create_line(x - 22, feet - 31, x - 36, feet - 22,
                      fill="#515b63", width=7)
        c.create_line(x + 22, feet - 31, x + 36, feet - 22,
                      fill="#515b63", width=7)
        # Cracks in the stone.
        c.create_line(x - 5, feet - 94, x + 2, feet - 82, x - 2,
                      feet - 73, fill="#4c565d", width=2)
        c.create_line(x + 17, feet - 137, x + 10, feet - 130,
                      fill="#5c656b", width=2)

    def draw_cave(self, x, feet):
        c = self.canvas
        if x < -230 or x > WIDTH + 150:
            return
        # Rocky mound and dark entrance.
        c.create_polygon(x - 110, feet, x - 95, feet - 74, x - 45, feet - 126,
                         x + 22, feet - 138, x + 91, feet - 80,
                         x + 119, feet, fill="#727b75", outline="#424b48", width=4)
        c.create_oval(x - 50, feet - 100, x + 64, feet + 2,
                      fill="#26343a", outline="#3e4946", width=4)
        c.create_oval(x - 32, feet - 78, x + 44, feet + 1,
                      fill="#101c25", outline="")
        # A faint blue glimmer inside.
        c.create_oval(x - 8, feet - 45, x + 15, feet - 14,
                      fill="#294f60", outline="")
        for dx, dy in ((-78, -70), (-55, -105), (52, -99), (83, -55)):
            c.create_oval(x + dx - 5, feet + dy - 4,
                          x + dx + 5, feet + dy + 4,
                          fill="#9eaa9f", outline="")

    def draw_sandwich(self, x, y):
        c = self.canvas
        c.create_polygon(x - 14, y + 5, x + 13, y + 5,
                         x + 9, y - 9, x - 11, y - 9,
                         fill="#e9c47b", outline="#916b3e", width=2)
        c.create_polygon(x - 10, y - 5, x + 10, y - 5,
                         x + 1, y - 17, fill="#f5e1a6", outline="#916b3e", width=1)
        c.create_line(x - 9, y - 1, x + 9, y - 1, fill="#5d8a4d", width=3)
        c.create_line(x - 6, y + 2, x + 7, y + 2, fill="#b45c45", width=2)

    def draw_speech(self, x, y, message, fill):
        c = self.canvas
        width = min(300, max(170, len(message) * 6.2))
        left = max(8, min(WIDTH - width - 8, x - width / 2))
        c.create_rectangle(left, y - 29, left + width, y + 8,
                           fill=fill, outline="#393d3a", width=2)
        c.create_polygon(x - 8, y + 7, x + 4, y + 7, x - 2, y + 18,
                         fill=fill, outline="#393d3a")
        c.create_text(left + width / 2, y - 10, text=message,
                      font=("Arial", 10, "bold"), fill="#292b28",
                      width=width - 14, justify="center")

    # ------------------------------------------------------------------ UI
    def draw_hud(self):
        c = self.canvas
        # Compact location and controls plaque.
        c.create_rectangle(14, 12, 292, 54, fill="#24362e", outline="#d7c69a", width=2)
        c.create_text(27, 24, text="Conker FX", anchor="w",
                      fill="#f6e7bc", font=("Arial", 11, "bold"))
        location = "HUNGOVER" if self.scene == "yard" else "THE STREAM"
        c.create_text(27, 41, text=location, anchor="w",
                      fill="#c5d9ba", font=("Arial", 8, "bold"))
        c.create_rectangle(WIDTH - 225, 13, WIDTH - 14, 48,
                           fill="#24362e", outline="#d7c69a", width=2)
        c.create_text(WIDTH - 205, 30, text="A / D  MOVE     SPACE  JUMP     E  ACTION",
                      anchor="w", fill="#f6e7bc", font=("Arial", 8, "bold"))
        if self.hint_timer > 0 and self.dialogue is None:
            c.create_rectangle(230, HEIGHT - 56, 730, HEIGHT - 23,
                               fill="#293a2f", outline="#d7c69a", width=1)
            c.create_text(480, HEIGHT - 39, text=self.hint,
                          fill="#f4edce", font=("Arial", 10, "bold"),
                          width=480, justify="center")

    def draw_dialogue(self):
        c = self.canvas
        speaker, line = self.dialogue[self.dialogue_index]
        c.create_rectangle(20, 478, WIDTH - 20, HEIGHT - 16,
                           fill="#202c2b", outline="#e2c990", width=3)
        c.create_rectangle(34, 490, 166, 568,
                           fill="#455d4a", outline="#c8b27d", width=2)
        if speaker == "Conker":
            self.draw_conker(100, 565, self.player["facing"], 0)
        elif speaker == "Birdy":
            self.draw_birdy(100, 567, sleeping=False)
        else:
            self.draw_gargoyle(100, 566, fallen=False)
        c.create_text(190, 499, text=speaker.upper(), anchor="w",
                      fill="#e9ce91", font=("Arial", 10, "bold"))
        c.create_text(190, 529, text=line, anchor="w",
                      fill="#fff8e7", font=("Arial", 13), width=700,
                      justify="left")
        c.create_text(WIDTH - 42, HEIGHT - 31, text="E  /  CLICK TO CONTINUE",
                      anchor="e", fill="#c7d5c3", font=("Arial", 8, "bold"))

    def draw_title_screen(self):
        c = self.canvas
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#142b29", stipple="gray50", outline="")
        c.create_rectangle(180, 90, 780, 500, fill="#263b31",
                           outline="#dfc58b", width=4)
        c.create_text(480, 155, text="CONKER FX", fill="#f5d58c",
                      font=("Arial", 34, "bold"))
        c.create_text(480, 199, text="PYTHON FUR DAY", fill="#ecedd5",
                      font=("Arial", 17, "bold"))
        c.create_line(300, 225, 660, 225, fill="#a4b88a", width=2)
        c.create_text(480, 263, text="Episodes from Scarecrow to Gargoyle port - recreation",
                      fill="#e2e4cd", font=("Arial", 13))
        c.create_text(480, 307, text="Meet Birdy  •  Cross the stream  •  Bonk a gargoyle!",
                      fill="#cbd9bc", font=("Arial", 11))
        c.create_rectangle(370, 358, 590, 405, fill="#b77a43",
                           outline="#f2d9a1", width=3)
        c.create_text(480, 381, text="START ADVENTURE",
                      fill="#fff4d7", font=("Arial", 13, "bold"))
        c.create_text(480, 450, text="A / D or ← / → : Walk     SPACE : Jump     E : Interact",
                      fill="#e4e5ce", font=("Arial", 10))
        c.create_text(480, 474, text="You can also click Birdy when you are close.",
                      fill="#b9c9ae", font=("Arial", 9))
        c.create_text(480, 535, text="Press ENTER, SPACE, or click to begin  •  ESC to quit",
                      fill="#f1d18d", font=("Arial", 12, "bold"))

    def draw_transition(self):
        c = self.canvas
        c.create_rectangle(270, 240, 690, 330, fill="#20352e",
                           outline="#ead09a", width=3)
        label = "THE STREAM" if self.scene == "stream" else "HUNGOVER"
        c.create_text(480, 274, text=label, fill="#f2d99c",
                      font=("Arial", 22, "bold"))
        c.create_text(480, 305, text="A new part of the countryside...",
                      fill="#e1e8d7", font=("Arial", 10))

    def draw_pause_menu(self):
        c = self.canvas
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#101b1a",
                           stipple="gray50", outline="")
        c.create_rectangle(275, 190, 685, 475, fill="#263a31",
                           outline="#e0c58b", width=3)
        c.create_text(480, 238, text="PAUSED", fill="#f4d694",
                      font=("Arial", 27, "bold"))
        c.create_rectangle(360, 335, 600, 385, fill="#527b58",
                           outline="#e4d09c", width=2)
        c.create_text(480, 360, text="RESUME", fill="#fff4d7",
                      font=("Arial", 13, "bold"))
        c.create_rectangle(360, 400, 600, 450, fill="#9b5142",
                           outline="#e4d09c", width=2)
        c.create_text(480, 425, text="QUIT GAME", fill="#fff4d7",
                      font=("Arial", 13, "bold"))
        c.create_text(480, 465, text="ESC: resume    Q: quit",
                      fill="#cbd9bc", font=("Arial", 9))

    def draw_overlay(self, title, subtitle):
        c = self.canvas
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#101b1a", stipple="gray50", outline="")
        c.create_rectangle(275, 225, 685, 370, fill="#263a31",
                           outline="#e0c58b", width=3)
        c.create_text(480, 277, text=title, fill="#f4d694",
                      font=("Arial", 26, "bold"))
        c.create_text(480, 325, text=subtitle, fill="#e4e8d7",
                      font=("Arial", 12))

    def draw_ending(self):
        c = self.canvas
        c.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#142b29", stipple="gray50", outline="")
        c.create_rectangle(145, 110, 815, 492, fill="#263b31",
                           outline="#dfc58b", width=4)
        c.create_text(480, 180, text="ADVENTURE COMPLETE!",
                      fill="#f5d58c", font=("Arial", 28, "bold"))
        c.create_text(480, 238, text="Conker enters into the cave... 🐿",
                      fill="#ecedd5", font=("Arial", 14))
        self.draw_conker(380, 390, 1, 0)
        c.create_text(480, 435, text="Birdy is asleep. The gargoyle is gone. Nice work!",
                      fill="#cbd9bc", font=("Arial", 12))
        c.create_text(480, 468, text="Press R to return to the title screen, or ENTER to play again.",
                      fill="#f1d18d", font=("Arial", 10, "bold"))

    def draw_particles(self):
        c = self.canvas
        camera = self.camera_x if self.scene == "stream" else 0
        for p in self.particles:
            x = p["x"] - camera
            y = p["y"]
            size = p["size"]
            c.create_oval(x - size, y - size, x + size, y + size,
                          fill="#c5b99b", outline="")

    # ------------------------------------------------------------------ loop
    def loop(self):
        now = time.perf_counter()
        dt = min(0.04, now - self.last_time)
        self.last_time = now
        self.update(dt)
        self.draw()
        self.root.after(FPS_MS, self.loop)


def main():
    root = tk.Tk()
    ZigzagFX(root)
    root.mainloop()


if __name__ == "__main__":
    main()
