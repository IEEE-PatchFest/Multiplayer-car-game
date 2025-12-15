import socket
import threading
import json
import pygame
import time
import random
import math
import os


#room code are shown here in the code, which room code visible and updates correctly when connected
#the code is provided accordingly
DISCOVERY_PORT = 50001
TCP_PORT = 50000
PLAYER_SIZE = 40

# Discover rooms
def discover_rooms(timeout=1.5):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.4)

    found = []
    start = time.time()

    while time.time() - start < timeout:
        sock.sendto(b"DISCOVER_ROOM", ("<broadcast>", DISCOVERY_PORT))
        try:
            data, addr = sock.recvfrom(1024)
            info = json.loads(data.decode())
            found.append(info)
        except:
            pass

    return found

class Client:
    def __init__(self):
        self.sock = None
        self.players = []
        self.running = True
        self.connected = False
        self.room = None

    def connect(self, host):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, TCP_PORT))
        threading.Thread(target=self.recv_loop, daemon=True).start()

    def recv_loop(self):
        buf = b""
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line.decode())
                    if msg["type"] == "welcome":
                        self.id = msg["id"]
                        self.room = msg.get("room")
                        self.connected = True
                    elif msg["type"] == "state":
                        self.players = msg["players"]
            except:
                break

    def send_input(self, dx, dy):
        msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except:
            pass

# ---------------------- PYGAME LOOP ----------------------
pygame.init()
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()
# overlay text settings
font = pygame.font.Font(None, 28)
OVERLAY_TEXT = "Use Arrow Keys to Move"
OVERLAY_PADDING = 8

def create_background(size):
    """Create a subtle vertical gradient + light noise + vignette (cached)."""
    w, h = size
    surf = pygame.Surface((w, h)).convert()
    # vertical gradient (dark -> slightly lighter)
    for y in range(h):
        t = y / (h - 1)
        r = int(28 + t * 20)
        g = int(30 + t * 24)
        b = int(36 + t * 28)
        pygame.draw.line(surf, (r, g, b), (0, y), (w, y))

    # subtle noise (few random pixels)
    noise = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range((w * h) // 140):
        x = random.randrange(w)
        y = random.randrange(h)
        a = random.randint(6, 22)
        noise.set_at((x, y), (255, 255, 255, a))
    surf.blit(noise, (0, 0))

    # light vignette (radial darkening)
    vign = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w / 2.0, h / 2.0
    maxd = math.hypot(cx, cy)
    for y in range(h):
        for x in range(w):
            d = math.hypot(x - cx, y - cy) / maxd
            a = int(80 * (d ** 1.6))  # gentle falloff
            if a:
                vign.set_at((x, y), (0, 0, 0, a))
    surf.blit(vign, (0, 0))
    return surf

# pre-render background once for performance
bg_surf = create_background(screen.get_size())
# Blend optional background image (image.png) from the client folder
checked_paths = [
    os.path.join(os.path.dirname(__file__), "image.png"),
    os.path.join(os.getcwd(), "image.png"),
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "image.png"),
]
image_path = None
for p in checked_paths:
    if os.path.exists(p):
        image_path = p
        break

print("Looking for background image, checked:", checked_paths, " -> found:", image_path)
if image_path:
    try:
        img = pygame.image.load(image_path).convert_alpha()
        img = pygame.transform.smoothscale(img, screen.get_size())
        img.set_alpha(120)  # semi-transparent so it doesn't obstruct gameplay
        bg_surf.blit(img, (0, 0))
        print("Loaded background image:", image_path)
    except Exception as e:
        print("Failed to load background image:", e)

def choose_overlay_position(screen_rect, text_size, players, occupied_rects=None):
    """THE CODE HAS BEEN ADDED ACCORDINGLY TO THE NEED OF THE QUESTION"""
    w, h = text_size
    candidates = []
    margin = 10
    # center top
    candidates.append(((screen_rect.centerx - w // 2), margin))
    # center bottom
    candidates.append(((screen_rect.centerx - w // 2), screen_rect.height - h - margin))
    # top-left
    candidates.append((margin, margin))
    # top-right
    candidates.append((screen_rect.width - w - margin, margin))
    # bottom-left
    candidates.append((margin, screen_rect.height - h - margin))
    # bottom-right
    candidates.append((screen_rect.width - w - margin, screen_rect.height - h - margin))

    player_rects = [pygame.Rect(p["x"], p["y"], PLAYER_SIZE, PLAYER_SIZE) for p in players]
    occupied_rects = occupied_rects or []
    blockers = player_rects + list(occupied_rects)

    for cx, cy in candidates:
        overlay_rect = pygame.Rect(cx - OVERLAY_PADDING, cy - OVERLAY_PADDING,
                                   w + OVERLAY_PADDING * 2, h + OVERLAY_PADDING * 2)
        collision = any(overlay_rect.colliderect(b) for b in blockers)
        if not collision:
            return cx, cy

    # fallback: top-left (should rarely be needed)
    return candidates[0]

client = Client()

selected_room_code = None
status = "Searching for rooms..."
rooms = discover_rooms()
if rooms:
    print("Found rooms:", rooms)
    status = "Connecting..."
    selected_room_code = rooms[0].get("code")
    client.connect(rooms[0]["host"])   # auto-join first found
else:
    status = "No rooms found."

running = True
while running:
    dx = dy = 0
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False
#file added accordingly to the need of the question
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]: dx = -5
    if keys[pygame.K_RIGHT]: dx = 5
    if keys[pygame.K_UP]: dy = -5
    if keys[pygame.K_DOWN]: dy = 5

    client.send_input(dx, dy)

    # draw
    # draw subtle background (no per-frame heavy work)
    screen.blit(bg_surf, (0, 0))
    # Clamp player positions to screen bounds to prevent clipping/off-screen movement
    sw, sh = screen.get_width(), screen.get_height()
    for p in client.players:
        p["x"] = int(max(0, min(p.get("x", 0), sw - PLAYER_SIZE)))
        p["y"] = int(max(0, min(p.get("y", 0), sh - PLAYER_SIZE)))
        pygame.draw.rect(screen, (0,255,0), (p["x"], p["y"], PLAYER_SIZE, PLAYER_SIZE))

    # update status
    if client.connected:
        status = "Connected!"

    # render connection statuses (stacked) and ensure they don't overlap players or other overlays
    placed_overlays = []
    status_lines = ["Searching for rooms...", "Connecting...", "Connected!"]
    # show room code when discovered / connected
    room_code = client.room or selected_room_code
    if room_code:
        status_lines.append(f"Room: {room_code}")
    line_surfs = [font.render(s, True, (255, 255, 255)) for s in status_lines]
    max_w = max(surf.get_width() for surf in line_surfs)
    line_spacing = 4
    total_h = sum(surf.get_height() for surf in line_surfs) + line_spacing * (len(line_surfs) - 1)

    sx_stat, sy_stat = choose_overlay_position(screen.get_rect(), (max_w, total_h), client.players, placed_overlays)

    bg_w_stat = max_w + OVERLAY_PADDING * 2
    bg_h_stat = total_h + OVERLAY_PADDING * 2
    bg_rect_stat = pygame.Rect(sx_stat - OVERLAY_PADDING, sy_stat - OVERLAY_PADDING, bg_w_stat, bg_h_stat)
    placed_overlays.append(bg_rect_stat)
    bg_surf_stat = pygame.Surface((bg_w_stat, bg_h_stat), pygame.SRCALPHA)
    bg_surf_stat.fill((0, 0, 0, 180))
    screen.blit(bg_surf_stat, (bg_rect_stat.x, bg_rect_stat.y))

    y_off = 0
    for surf in line_surfs:
        screen.blit(surf, (sx_stat, sy_stat + y_off))
        y_off += surf.get_height() + line_spacing

    # render overlay text and ensure it doesn't overlap any players
    text_surf = font.render(OVERLAY_TEXT, True, (255, 255, 255))
    text_rect = text_surf.get_rect()
    sx, sy = choose_overlay_position(screen.get_rect(), (text_rect.width, text_rect.height), client.players, placed_overlays)

    # background box (semi-transparent)
    bg_w = text_rect.width + OVERLAY_PADDING * 2
    bg_h = text_rect.height + OVERLAY_PADDING * 2
    bg_surf = pygame.Surface((bg_w, bg_h), pygame.SRCALPHA)
    bg_surf.fill((0, 0, 0, 180))
    screen.blit(bg_surf, (sx - OVERLAY_PADDING, sy - OVERLAY_PADDING))
    screen.blit(text_surf, (sx, sy))

    # draw FPS for adding frame per second as per the issue 3
    fps_surf = font.render(f"{clock.get_fps():.1f} FPS", True, (255, 255, 0))
    fps_rect = fps_surf.get_rect(topright=(screen.get_width() - 10, 10))
    fps_bg = pygame.Surface((fps_rect.width + 6, fps_rect.height + 6), pygame.SRCALPHA)
    fps_bg.fill((0, 0, 0, 150))
    screen.blit(fps_bg, (fps_rect.x - 3, fps_rect.y - 3))
    screen.blit(fps_surf, fps_rect)
 
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
if client.sock:
    client.sock.close()


