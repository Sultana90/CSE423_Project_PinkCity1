
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
from OpenGL.GLUT import GLUT_BITMAP_HELVETICA_18
import random, math, time, sys

# -------------------------
# Config / Globals
# -------------------------
WINDOW_W, WINDOW_H = 1000, 800
camera_pos = [0, 140, 800]
GRID_LENGTH = 600

# Game state
game_started = False
game_over_flag = False
menu_angle = 0.0
world_offset = 0.0        # world moves toward camera (makes player appear to fly)
base_speed = 2.0
world_speed = base_speed
speed_increase_rate = 0.0006  # increases speed per frame
score = 0
lives = 25
max_lives = 25

# Player (smiley) state
smiley_x = 0.0
smiley_y = 60.0
SMILEY_RADIUS = 40.0
smiley_step = 6.0

# Building generation
buildings = []
last_building_z = -1000

# Interactive objects
foods = []         # food items (regular, bonus, heart)
obstacles = []     # stationary cubes
enemies = []       # enemy balls that move + shoot
enemy_bullets = [] # bullets shot by enemies
particles = []     # simple particle effects
trails = []        # for speed boost trail

rng = random.Random(42)
time_last_spawn = 0

# Power-ups
magnet_active = False
magnet_timer = 0.0
SPEED_BOOST_ACTIVE = False
speed_boost_timer = 0.0

# Visual effects
screen_shake = 0.0
shake_timer = 0.0

# Spawn control
SPAWN_AHEAD_DISTANCE = 4000
BUILDING_SPACING = 240

# Enemy shooting control
base_enemy_shoot_prob = 0.005   # base per-frame probability (small)
enemy_shoot_increase_factor = 0.008  # increases with world_offset
enemy_shoot_prob_cap = 0.12     # cap so it doesn't get insane

# For timing
last_time_ms = 0

# -------------------------
# Utility functions
# -------------------------
def rand_color(minv=0.25, maxv=1.0):
    return (rng.uniform(minv, maxv), rng.uniform(minv, maxv), rng.uniform(minv, maxv))

def distance(a, b):
    return math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2)

# -------------------------
# Drawing helpers
# -------------------------
def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    # Draw screen-space text using orthographic projection
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity()
    glColor3f(1, 1, 1)
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix(); glMatrixMode(GL_PROJECTION); glPopMatrix(); glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def draw_cube_at(x, y, z, sx, sy, sz):
    glPushMatrix()
    glTranslatef(x, y, z)
    glScalef(sx, sy, sz)
    glutSolidCube(1.0)
    glPopMatrix()

def draw_star(x, y, z, size, rot):
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(rot, 0, 1, 0)
    glScalef(size, size, size)
    glPushMatrix()
    glRotatef(90, 1, 0, 0)
    glutSolidCone(0.5, 1.0, 8, 4)
    glPopMatrix()
    glPushMatrix()
    glRotatef(-90, 1, 0, 0)
    glutSolidCone(0.5, 1.0, 8, 4)
    glPopMatrix()
    glPopMatrix()

# -------------------------
# Smiley Drawing (face variations)
# -------------------------
def draw_smiley_face(x, y, z, mood="happy", rotate_deg=0.0):
    glPushMatrix()
    glTranslatef(x, y, z)
    if rotate_deg:
        glRotatef(rotate_deg, 0, 1, 0)

    # Face color by mood
    if mood == "happy":
        glColor3f(1.0, 0.75, 0.80)
    elif mood == "neutral":
        glColor3f(1.0, 0.68, 0.7)
    elif mood == "sad":
        glColor3f(0.9, 0.6, 0.6)
    else:
        glColor3f(0.75, 0.4, 0.4)

    quad = gluNewQuadric()
    gluSphere(quad, SMILEY_RADIUS, 36, 24)

    # Eyes
    glColor3f(0, 0, 0)
    glPushMatrix(); glTranslatef(-15, 10, 35); gluSphere(quad, 7, 8, 8); glPopMatrix()
    glPushMatrix(); glTranslatef(15, 10, 35); gluSphere(quad, 7, 8, 8); glPopMatrix()

    # Mouth
    glColor3f(0,0,0)
    if mood == "happy":
        for a in range(-60, 61, 12):
            rad = math.radians(a)
            rx = math.sin(rad)*24
            ry = -math.cos(rad)*6 - 15
            glPushMatrix()
            glTranslatef(rx, ry, 34)
            glScalef(4, 4, 2)
            glutSolidCube(0.6)
            glPopMatrix()
    elif mood == "neutral":
        glPushMatrix(); glTranslatef(0, -18, 34); glScalef(20, 4, 2); glutSolidCube(1); glPopMatrix()
    elif mood == "sad":
        for a in range(120, 241, 12):
            rad = math.radians(a)
            rx = math.sin(rad)*24
            ry = -math.cos(rad)*6 - 5
            glPushMatrix()
            glTranslatef(rx, ry, 34)
            glScalef(4, 4, 2)
            glutSolidCube(0.6)
            glPopMatrix()
    else:
        glPushMatrix(); glTranslatef(0, -18, 34); glScalef(20, 4, 2); glutSolidCube(1); glPopMatrix()
        glColor3f(0.2,0.5,1.0)
        glPushMatrix(); glTranslatef(-10, 0, 35); gluSphere(quad, 4, 6, 6); glPopMatrix()

    glPopMatrix()

# -------------------------
# Buildings & world
# -------------------------
def generate_buildings_row(z_pos):
    for side in (-1, 1):
        x_edge = side * (GRID_LENGTH - 120)
        h = rng.randint(110, 260)
        w = rng.randint(50, 95)
        d = rng.randint(60, 120)
        color = rand_color(0.25, 0.98)
        buildings.append({
            "x": x_edge,
            "w": w, "h": h, "d": d,
            "z": z_pos,
            "color": color
        })

def ensure_buildings():
    global last_building_z
    # Keep generating ahead while the farthest-generated z is within SPAWN_AHEAD_DISTANCE
    while (last_building_z + world_offset) > -SPAWN_AHEAD_DISTANCE:
        generate_buildings_row(last_building_z - BUILDING_SPACING)
        last_building_z -= BUILDING_SPACING
    cleanup_buildings()

def cleanup_buildings():
    global buildings
    buildings = [b for b in buildings if (b["z"] + world_offset) < 1200 and (b["z"] + world_offset) > -SPAWN_AHEAD_DISTANCE - 400]

def draw_buildings():
    cam_z = camera_pos[2]
    near_z = -4000
    far_z = cam_z + 200
    for b in buildings:
        z_draw = b["z"] + world_offset
        if z_draw < near_z or z_draw > far_z:
            continue
        glPushMatrix()
        glTranslatef(b["x"], b["h"]/2.0, z_draw)
        glColor3f(*b["color"])
        glPushMatrix()
        glScalef(b["w"], b["h"], b["d"])
        glutSolidCube(1.0)
        glPopMatrix()
        glColor3f(0.05, 0.05, 0.05)
        half_w = int(b["w"]) // 2
        half_h = int(b["h"]) // 2
        zface = b["d"]/2.0 + 0.6
        window_spacing_x = max(20, b["w"] // 4)
        window_spacing_y = max(26, b["h"] // 8)
        window_size = min(12, window_spacing_x - 4)
        for wx in range(-half_w + 10, half_w - 10, window_spacing_x):
            for wy in range(-half_h + 12, half_h - 10, window_spacing_y):
                glBegin(GL_QUADS)
                glVertex3f(wx - window_size/2, wy - window_size/2, zface)
                glVertex3f(wx + window_size/2, wy - window_size/2, zface)
                glVertex3f(wx + window_size/2, wy + window_size/2, zface)
                glVertex3f(wx - window_size/2, wy + window_size/2, zface)
                glEnd()
        glPopMatrix()

# -------------------------
# Food / obstacles / enemies
# -------------------------
def spawn_food(z_pos):
    typ = rng.choices(["regular","bonus","heart","magnet","speed"], weights=[60,18,8,7,7], k=1)[0]
    x = rng.uniform(-GRID_LENGTH/2+40, GRID_LENGTH/2-40)
    y = rng.uniform(40, 140)
    size = 8 if typ=="regular" else (16 if typ=="bonus" else 12)
    foods.append({
        "x": x, "y": y, "z": z_pos,
        "type": typ, "size": size, "rot": rng.random()*360
    })

def spawn_obstacle(z_pos):
    x = rng.choice([-GRID_LENGTH+150, GRID_LENGTH-150, rng.uniform(-200,200)])
    y = rng.uniform(20, 40)
    size = rng.randint(18, 36)
    obstacles.append({"x": x,"y": y,"z": z_pos,"size": size})

def spawn_enemy(z_pos):
    side = rng.choice([-1,1])
    x = side * rng.uniform(150, GRID_LENGTH-200)
    y = rng.uniform(40, 140)
    speed = rng.uniform(0.6, 1.8)
    enemies.append({
        "x": x, "y": y, "z": z_pos,
        "speed": speed, "phase": rng.random()*math.pi*2,
        "last_shot": glutGet(GLUT_ELAPSED_TIME)
    })

def spawn_chunk(z_pos):
    for i in range(3):
        if rng.random() < 0.9:
            spawn_food(z_pos - i*30 + rng.uniform(-20,20))
    if rng.random() < 0.7:
        spawn_obstacle(z_pos + rng.uniform(-10,10))
    for i in range(2):
        if rng.random() < 0.85:
            spawn_enemy(z_pos + rng.uniform(-10,10))

# -------------------------
# Particles and bullets
# -------------------------
def spawn_particles(x,y,z, color=(1,1,0), count=18):
    for i in range(count):
        p = {
            "x": x, "y": y, "z": z,
            "vx": rng.uniform(-1.2,1.2),
            "vy": rng.uniform(0.2,2.0),
            "vz": rng.uniform(-1.2,1.2),
            "life": rng.uniform(0.4,1.2),
            "color": color
        }
        particles.append(p)

def spawn_enemy_bullet(ex, ey, ez, tx, ty, tz):
    dx = tx - ex; dy = ty - ey; dz = tz - ez
    mag = math.sqrt(dx*dx+dy*dy+dz*dz) + 1e-6
    speed = 5.0
    bx = dx/mag*speed; by = dy/mag*speed; bz = dz/mag*speed
    enemy_bullets.append({"x":ex,"y":ey,"z":ez,"vx":bx,"vy":by,"vz":bz,"life":6.0})

# -------------------------
# Game initialization
# -------------------------
def initialize_game():
    global game_started, world_offset, score, lives, world_speed, buildings, foods, obstacles, enemies, enemy_bullets, particles, trails, last_building_z, smiley_x, smiley_y, game_over_flag, time_last_spawn
    game_over_flag = False
    game_started = True
    world_offset = 0.0
    score = 0
    lives = max_lives
    world_speed = base_speed
    smiley_x = 0.0
    smiley_y = 60.0
    buildings.clear(); foods.clear(); obstacles.clear(); enemies.clear()
    enemy_bullets.clear(); particles.clear(); trails.clear()
    last_building_z = -400
    for i in range(40):
        generate_buildings_row(last_building_z - i*BUILDING_SPACING)
        last_building_z -= BUILDING_SPACING
    time_last_spawn = glutGet(GLUT_ELAPSED_TIME)

# -------------------------
# Update loop (physics, spawn, collisions)
# -------------------------
def update_sim(dt):
    global menu_angle, world_offset, score, world_speed, magnet_timer, magnet_active, speed_boost_timer, SPEED_BOOST_ACTIVE, screen_shake, shake_timer, last_building_z, time_last_spawn

    if not game_started:
        menu_angle = (menu_angle + 0.8 * dt*60) % 360
        return

    # Increase speed gradually with cap
    world_speed = min(base_speed * 3.0, world_speed + speed_increase_rate * dt*1000)

    if SPEED_BOOST_ACTIVE:
        world_speed = base_speed * 2.2
        speed_boost_timer -= dt
        if speed_boost_timer <= 0:
            SPEED_BOOST_ACTIVE = False
            world_speed = base_speed + (world_speed - base_speed) * 0.5

    # Scroll world
    world_offset += world_speed * dt*60
    score = int(world_offset * 0.15)

    # Generate buildings and keep spawning chunks ahead
    ensure_buildings()

    t = glutGet(GLUT_ELAPSED_TIME)
    if t - time_last_spawn > 400:
        spawn_z = -1200 + world_offset - rng.uniform(0, 400)
        spawn_chunk(spawn_z)
        time_last_spawn = t

    # update enemies: movement + shooting
    remove_enemies = []
    for e in enemies:
        e["x"] += math.sin((world_offset + e["phase"]*100)*0.005)*e["speed"]
        enemy_z = e["z"] + world_offset

        # compute per-frame shooting probability based on progress (world_offset)
        prog_factor = min(1.0, world_offset / 20000.0)  # 0..1 by 20k progress
        shoot_prob = base_enemy_shoot_prob + prog_factor * (enemy_shoot_prob_cap - base_enemy_shoot_prob)
        # further small scaling with world_speed
        shoot_prob = min(enemy_shoot_prob_cap, shoot_prob * (0.8 + world_speed/base_speed*0.4))

        # Allow enemies to shoot when they're within a reasonable forward range
        if -2200 < enemy_z < 600:
            # random chance to shoot this frame
            if rng.random() < shoot_prob:
                e["last_shot"] = t
                spawn_enemy_bullet(e["x"], e["y"], enemy_z, smiley_x, smiley_y, 0)

        # remove if far beyond camera to free memory
        if enemy_z > camera_pos[2] + 800:
            remove_enemies.append(e)
    for e in remove_enemies:
        if e in enemies: enemies.remove(e)

    # update bullets
    rem_b = []
    for b in enemy_bullets:
        b["x"] += b["vx"] * dt*60
        b["y"] += b["vy"] * dt*60
        b["z"] += b["vz"] * dt*60
        b["life"] -= dt
        if b["life"] <= 0 or abs(b["z"]) > 10000:
            rem_b.append(b)
    for b in rem_b:
        if b in enemy_bullets: enemy_bullets.remove(b)

    # particles
    rem_p = []
    for p in particles:
        p["x"] += p["vx"] * dt*60
        p["y"] += p["vy"] * dt*60
        p["z"] += p["vz"] * dt*60
        p["vy"] -= 9.8 * 0.02 * dt*60
        p["life"] -= dt
        if p["life"] <= 0:
            rem_p.append(p)
    for p in rem_p:
        if p in particles: particles.remove(p)

    # trails
    if SPEED_BOOST_ACTIVE:
        trails.append({"x":smiley_x, "y":smiley_y, "z":0, "life":0.6})
    rem_t = []
    for tr in trails:
        tr["life"] -= dt
        if tr["life"] <= 0:
            rem_t.append(tr)
    for tr in rem_t:
        if tr in trails: trails.remove(tr)

    # magnet effect
    if magnet_active:
        magnet_timer -= dt
        if magnet_timer <= 0:
            magnet_active = False

    # collisions with foods
    rem_foods = []
    for f in foods:
        fz = f["z"] + world_offset
        if magnet_active:
            dx = smiley_x - f["x"]; dy = smiley_y - f["y"]; dz = 0 - fz
            d = math.sqrt(dx*dx + dy*dy + dz*dz) + 1e-6
            pull = 40.0 * dt
            f["x"] += dx/d * pull
            f["y"] += dy/d * pull
            f["z"] += dz/d * pull
            fz = f["z"] + world_offset
        if abs(fz - 0) < 30 and math.hypot(smiley_x - f["x"], smiley_y - f["y"]) < (SMILEY_RADIUS + f["size"]):
            if f["type"] == "regular":
                spawn_particles(f["x"], f["y"], fz, color=(1,1,0), count=10)
                score += 10
            elif f["type"] == "bonus":
                spawn_particles(f["x"], f["y"], fz, color=(1,0.7,0.2), count=20)
                score += 50
            elif f["type"] == "heart":
                spawn_particles(f["x"], f["y"], fz, color=(1,0.2,0.5), count=18)
                global lives
                lives = min(max_lives, lives + 1)
            elif f["type"] == "magnet":
                magnet_active = True; magnet_timer = 5.0
            elif f["type"] == "speed":
                SPEED_BOOST_ACTIVE = True; speed_boost_timer = 2.0
            rem_foods.append(f)
    for f in rem_foods:
        if f in foods: foods.remove(f)

    # obstacle collisions
    for o in list(obstacles):
        oz = o["z"] + world_offset
        if abs(oz - 0) < 30 and math.hypot(smiley_x - o["x"], smiley_y - o["y"]) < (SMILEY_RADIUS + o["size"]/2):
            hit_collision(smiley_x, smiley_y, 0)
            try:
                obstacles.remove(o)
            except: pass

    # bullets collisions
    for b in list(enemy_bullets):
        if math.hypot(smiley_x - b["x"], smiley_y - b["y"]) < SMILEY_RADIUS:
            hit_collision(smiley_x, smiley_y, 0)
            try:
                enemy_bullets.remove(b)
            except: pass

    # cleanup lists by z-range
    foods[:] = [f for f in foods if f["z"] + world_offset < 1200 and f["z"] + world_offset > -SPAWN_AHEAD_DISTANCE - 400]
    obstacles[:] = [o for o in obstacles if o["z"] + world_offset < 1200 and o["z"] + world_offset > -SPAWN_AHEAD_DISTANCE - 400]
    enemies[:] = [e for e in enemies if e["z"] + world_offset < 1200 and e["z"] + world_offset > -SPAWN_AHEAD_DISTANCE - 400]

    # screen shake decay
    if shake_timer > 0:
        shake_timer -= dt
        screen_shake = shake_timer * 8
    else:
        screen_shake = 0.0

# -------------------------
# Hit handling
# -------------------------
def hit_collision(x,y,z):
    global lives, screen_shake, shake_timer
    spawn_particles(x,y,z, color=(1,0.1,0.1), count=22)
    screen_shake = 10.0
    shake_timer = 0.25
    lives -= 1
    if lives <= 0:
        game_over()

def game_over():
    global game_started, game_over_flag
    game_started = False
    game_over_flag = True

# -------------------------
# Rendering the scene
# -------------------------
def draw_ground():
    cam_z = 0
    grid_range = 2000
    grid_spacing = 50
    offset = world_offset % grid_spacing
    glColor3f(0,0,0)
    glBegin(GL_QUADS)
    glVertex3f(-GRID_LENGTH, 0, -grid_range)
    glVertex3f( GRID_LENGTH, 0, -grid_range)
    glVertex3f( GRID_LENGTH, 0, grid_range)
    glVertex3f(-GRID_LENGTH, 0, grid_range)
    glEnd()
    for z in range(-grid_range, grid_range, grid_spacing):
        z_line = z - offset
        shade = 0.28 if (z//grid_spacing)%2==0 else 0.92
        glColor3f(shade, shade, shade)
        glBegin(GL_LINES)
        glVertex3f(-GRID_LENGTH, 0.5, z_line)
        glVertex3f(GRID_LENGTH, 0.5, z_line)
        glEnd()
    for x in range(-GRID_LENGTH, GRID_LENGTH + 1, grid_spacing):
        glColor3f(0.3,0.3,0.3)
        glBegin(GL_LINES)
        glVertex3f(x, 0.5, -grid_range)
        glVertex3f(x, 0.5, grid_range)
        glEnd()

def draw_foods():
    for f in foods:
        z = f["z"] + world_offset
        if abs(z) > 80000: continue
        glPushMatrix()
        glTranslatef(f["x"], f["y"], z)
        if f["type"] == "regular":
            glColor3f(1,1,0); glutSolidSphere(f["size"], 10, 8)
        elif f["type"] == "bonus":
            glColor3f(1,0.9,0.2); draw_star(0,0,0,f["size"]*0.06, f["rot"])
            f["rot"] += 6.5
        elif f["type"] == "heart":
            glColor3f(1,0.2,0.5); glutSolidSphere(f["size"], 10, 8)
        elif f["type"] == "magnet":
            glColor3f(0.3,0.8,1.0); glutSolidSphere(f["size"], 10, 8)
        elif f["type"] == "speed":
            glColor3f(1.0,0.45,0.1); glutSolidSphere(f["size"], 8, 6)
        glPopMatrix()

def draw_obstacles():
    for o in obstacles:
        z = o["z"] + world_offset
        glColor3f(0.6,0.1,0.1)
        draw_cube_at(o["x"], o["y"], z, o["size"], o["size"], o["size"])

def draw_enemies():
    for e in enemies:
        z = e["z"] + world_offset
        glColor3f(1.0, 0.0, 0.0)
        draw_smiley_face(e["x"], e["y"], z, mood="neutral", rotate_deg=(world_offset*0.03)%360)

def draw_enemy_bullets():
    for b in enemy_bullets:
        glColor3f(1,0.2,0.2)
        glPushMatrix(); glTranslatef(b["x"], b["y"], b["z"]); glutSolidSphere(4,8,6); glPopMatrix()

def draw_particles():
    for p in particles:
        glColor3f(*p["color"])
        glPushMatrix(); glTranslatef(p["x"], p["y"], p["z"]); glutSolidSphere(2.2,6,4); glPopMatrix()

def draw_trails():
    for tr in trails:
        glColor3f(1,0.9,0.6)
        glPushMatrix(); glTranslatef(tr["x"], tr["y"], tr["z"]); glutSolidSphere(6 * tr["life"], 8,6); glPopMatrix()

# -------------------------
# Input handlers
# -------------------------
def keyboardListener(key, x, y):
    global game_started
    k = key.lower()
    if k == b'p' or k == b' ':
        # Start / Restart
        initialize_game()
    elif k == b'r':
        initialize_game()
    elif k == b'q':
        sys.exit(0)

def specialKeyListener(key, x, y):
    global smiley_x, smiley_y
    if key == GLUT_KEY_UP:
        smiley_y += smiley_step
    elif key == GLUT_KEY_DOWN:
        smiley_y -= smiley_step
    elif key == GLUT_KEY_RIGHT:
        smiley_x += smiley_step
    elif key == GLUT_KEY_LEFT:
        smiley_x -= smiley_step
    max_x = GRID_LENGTH/2 - 80
    min_x = -GRID_LENGTH/2 + 80
    smiley_x = max(min_x, min(max_x, smiley_x))
    smiley_y = max(45, min(220, smiley_y))

def mouseListener(button, state, x, y):
    pass

# -------------------------
# Main display / loop
# -------------------------
def setupCamera():
    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(80, WINDOW_W/WINDOW_H, 0.1, 10000)
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()
    sx = rng.uniform(-screen_shake, screen_shake)
    sy = rng.uniform(-screen_shake, screen_shake)
    gluLookAt(camera_pos[0]+sx, camera_pos[1]+sy, camera_pos[2], 0+sx, 60+sy, 0, 0,1,0)

def idle():
    global last_time_ms
    now = glutGet(GLUT_ELAPSED_TIME)
    if last_time_ms == 0:
        last_time_ms = now
    dt = (now - last_time_ms) / 1000.0
    if dt > 0.08:
        dt = 0.08
    update_sim(dt)
    last_time_ms = now
    glutPostRedisplay()

def showScreen():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0,0,WINDOW_W,WINDOW_H)
    setupCamera()

    if not game_started:
        if game_over_flag:
            draw_text(WINDOW_W//2 - 80, WINDOW_H - 100, "GAME OVER")
            draw_text(WINDOW_W//2 - 150, WINDOW_H - 60, f"Final Score: {score}")
            draw_text(WINDOW_W//2 - 150, WINDOW_H - 20, "Press P or SPACE to Restart")
        else:
            draw_text(WINDOW_W//2 - 120, WINDOW_H - 80, "Game Name: Pink City")
            draw_text(WINDOW_W//2 - 150, WINDOW_H - 120, "Press P or SPACE to Start")
            draw_smiley_face(0, smiley_y, 0, mood="happy", rotate_deg=menu_angle)
    else:
        draw_ground()
        draw_buildings()
        draw_foods()
        draw_obstacles()
        draw_enemies()
        draw_enemy_bullets()
        draw_particles()
        draw_trails()
        mood = "happy" if lives >= 3 else ("neutral" if lives == 2 else ("sad" if lives == 1 else "cry"))
        draw_smiley_face(smiley_x, smiley_y, 0, mood=mood, rotate_deg=0)

        # HUD
        draw_text(20, WINDOW_H - 30, f"SCORE: {score}   LIVES: {lives}   SPEED: {world_speed:.1f}")
        if magnet_active:
            draw_text(20, WINDOW_H - 60, f"MAGNET ACTIVE ({magnet_timer:.1f}s)")
        if SPEED_BOOST_ACTIVE:
            draw_text(20, WINDOW_H - 90, f"SPEED BOOST ({speed_boost_timer:.1f}s)")

    glutSwapBuffers()

# -------------------------
# Boot / Main
# -------------------------
def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_W, WINDOW_H)
    glutInitWindowPosition(50, 50)
    glutCreateWindow(b"Pink City - Endless Runner Prototype")
    glEnable(GL_DEPTH_TEST)
    glClearColor(0.05,0.05,0.06,1.0)
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)
    initialize_game()
    glutMainLoop()

if __name__ == "__main__":
    main()
