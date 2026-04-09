import tkinter as tk
import random
import math

# --- CONFIG ---
POP_SIZE = 15 # Multiple ants simulate, but only 1 is visible
WIDTH, HEIGHT = 1000, 600
UI_COLOR = "#00ffcc"

def random_rgb():
    return f'#{random.randint(100,255):02x}{random.randint(100,255):02x}{random.randint(100,255):02x}'

class Ant:
    def __init__(self, canvas, brain_weights=None, stats=None):
        self.canvas = canvas
        
        # --- PHYSICAL GENETICS ---
        if stats:
            self.muscle = stats['muscle'] + random.uniform(-0.12, 0.12)
            self.abdomen = stats['abdomen'] + random.uniform(-0.12, 0.12)
            self.antenna_stat = stats['antenna'] + random.uniform(-0.12, 0.12)
        else:
            self.muscle, self.abdomen, self.antenna_stat = [random.uniform(-1, 1) for _ in range(3)]

        # --- NEURAL BRAIN ---
        # Input: [Dist to Rock, Energy, Slope] -> Output: Speed
        if brain_weights:
            self.weights = [w + random.uniform(-0.08, 0.08) for w in brain_weights]
        else:
            self.weights = [random.uniform(-1, 1) for _ in range(4)]

        # --- ATTRIBUTES ---
        self.max_speed = 4.2 + (self.muscle * 2.2) - (self.abdomen * 0.6)
        self.max_energy = 130 + (self.abdomen * 85) - (self.antenna_stat * 35)
        self.vision = 110 + (self.antenna_stat * 85)
        self.energy = self.max_energy
        self.distance = 0
        self.alive = True
        self.color = random_rgb()
        
        # --- RENDER ASSETS ---
        self.tag = f"ant_{random.random()}"
        self.parts = [] # Store IDs of body parts to toggle visibility
        
        abd_r = max(4, 12 + (self.abdomen * 8))
        ant_l = max(4, 12 + (self.antenna_stat * 18))
        
        # Draw parts
        self.parts.append(self.canvas.create_oval(-abd_r*2, -abd_r, 0, abd_r, fill=self.color, outline="white", tags=self.tag))
        self.parts.append(self.canvas.create_oval(-6, -6, 6, 6, fill=self.color, tags=self.tag))
        self.parts.append(self.canvas.create_oval(6, -7, 20, 7, fill=self.color, outline="white", tags=self.tag))
        self.parts.append(self.canvas.create_line(14, -2, 14+ant_l, -ant_l/2, fill="white", tags=self.tag))
        self.parts.append(self.canvas.create_line(14, 2, 14+ant_l, ant_l/2, fill="white", tags=self.tag))
        for i in range(3):
            lx = -12 + (i*10)
            self.parts.append(self.canvas.create_line(lx, 0, lx-6, 15, fill=self.color, width=2, tags=self.tag))
            self.parts.append(self.canvas.create_line(lx, 0, lx-6, -15, fill=self.color, width=2, tags=self.tag))

        self.canvas.move(self.tag, 50, 300)

    def set_visible(self, visible):
        state = "normal" if visible else "hidden"
        for part in self.parts:
            self.canvas.itemconfig(part, state=state)

    def think(self, dist_to_rock, slope):
        n_dist = 1.0 - (min(dist_to_rock, self.vision) / self.vision)
        n_energy = self.energy / self.max_energy
        decision = (n_dist * self.weights[0]) + (n_energy * self.weights[1]) + (slope * self.weights[2]) + self.weights[3]
        return 1.0 + max(0, min(1.8, decision))

    def update(self, obstacles, ground_func, world_offset):
        if not self.alive: return
        
        # Get center for sensing
        bbox = self.canvas.bbox(self.tag)
        if not bbox: return
        cx, cy = (bbox[0]+bbox[2])/2, (bbox[1]+bbox[3])/2
        
        # Sensing
        closest_rock = self.vision
        for ob in obstacles:
            ox = self.canvas.coords(ob)
            if 0 < (ox[0] - cx) < self.vision and abs(ox[1] - cy) < 60:
                closest_rock = ox[0] - cx
                break
        
        slope = (ground_func(self.distance + 25) - ground_func(self.distance)) / 25
        speed_mult = self.think(closest_rock, slope)
        
        move_x = (self.max_speed / 2.5) * speed_mult
        cost = (0.06 + (abs(self.muscle)*0.03) + (self.abdomen*0.02)) * speed_mult
        
        target_y = ground_func(self.distance + move_x + world_offset)
        self.canvas.move(self.tag, move_x, target_y - cy)
        
        self.distance += move_x
        self.energy -= cost
        if self.energy <= 0:
            self.alive = False
            self.set_visible(False)
            self.canvas.delete(self.tag)

class AdaptiveSim:
    def __init__(self, root):
        self.root = root
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#050508", highlightthickness=0)
        self.canvas.pack()
        self.canvas.world_offset = 0
        
        self.gen = 1
        self.best_brain = None
        self.best_stats = None
        self.obstacles = []
        
        # HUD ELEMENTS
        self.stat_panel = self.canvas.create_text(20, 20, anchor="nw", fill="white", font=("Courier", 11, "bold"))
        self.canvas.create_rectangle(30, HEIGHT-60, 280, HEIGHT-35, fill="#111", outline=UI_COLOR, width=2)
        self.stamina_fill = self.canvas.create_rectangle(32, HEIGHT-58, 278, HEIGHT-37, fill=UI_COLOR, outline="")
        self.stamina_lbl = self.canvas.create_text(32, HEIGHT-75, text="NEURAL ENERGY CORE", fill=UI_COLOR, font=("Courier", 9))

        self.spawn()
        self.loop()

    def ground_height(self, x):
        return 420 + math.sin(x * 0.009) * 65 + math.sin(x * 0.002) * 115

    def spawn(self):
        self.ants = [Ant(self.canvas, self.best_brain, self.best_stats) for _ in range(POP_SIZE)]
        # Hide everyone initially
        for a in self.ants: a.set_visible(False)
        self.generate_terrain()

    def generate_terrain(self):
        for ob in self.obstacles: self.canvas.delete(ob)
        self.obstacles = []
        for _ in range(15):
            rx = random.randint(400, 3500)
            ry = self.ground_height(rx + self.canvas.world_offset)
            self.obstacles.append(self.canvas.create_rectangle(rx, ry-45, rx+25, ry, fill="#1a1a1a", outline="#444"))

    def loop(self):
        alive_ants = [a for a in self.ants if a.alive]
        
        if not alive_ants:
            winner = max(self.ants, key=lambda a: a.distance)
            self.best_brain = winner.weights
            self.best_stats = {'muscle': winner.muscle, 'abdomen': winner.abdomen, 'antenna': winner.antenna_stat}
            self.gen += 1
            self.canvas.world_offset = 0
            self.spawn()
        else:
            # Logic to find the leader
            leader = max(alive_ants, key=lambda a: a.distance)
            
            # Visibility logic: Only the leader is shown
            for a in alive_ants:
                a.set_visible(a == leader)

            lx = self.canvas.bbox(leader.tag)[0]
            if lx > WIDTH * 0.5:
                shift = lx - WIDTH * 0.5
                self.canvas.world_offset += shift
                for a in alive_ants: self.canvas.move(a.tag, -shift, 0)
                for ob in self.obstacles: self.canvas.move(ob, -shift, 0)
                
                if random.random() < 0.04:
                    nx = WIDTH + random.randint(100, 500)
                    ny = self.ground_height(nx + self.canvas.world_offset)
                    self.obstacles.append(self.canvas.create_rectangle(nx, ny-45, nx+25, ny, fill="#1a1a1a", outline="#444"))

            for a in alive_ants: 
                a.update(self.obstacles, self.ground_height, self.canvas.world_offset)
            
            self.obstacles = [ob for ob in self.obstacles if self.canvas.coords(ob)[2] > -100]

            # UPDATE HUD
            e_ratio = max(0, leader.energy / leader.max_energy)
            self.canvas.coords(self.stamina_fill, 32, HEIGHT-58, 32 + (246 * e_ratio), HEIGHT-37)
            self.canvas.itemconfig(self.stamina_fill, fill=UI_COLOR if e_ratio > 0.25 else "#ff3333")
            
            stats_display = (f"SIMULATION ACTIVE // GEN: {self.gen}\n"
                             f"PROGRESS: {int(leader.distance)}m\n"
                             f"--------------------------\n"
                             f"MUSCLE:   {leader.muscle:+.3f}\n"
                             f"ABDOMEN:  {leader.abdomen:+.3f}\n"
                             f"ANTENNAE: {leader.antenna_stat:+.3f}\n"
                             f"BRAIN:    ADAPTIVE NEURAL")
            self.canvas.itemconfig(self.stat_panel, text=stats_display)

        self.root.after(10, self.loop)

root = tk.Tk()
root.title("Invisible Swarm Evolution")
AdaptiveSim(root)
root.mainloop()