import socket
import threading
import json
import pygame
import time
import random
import math
import os
import logging
from datetime import datetime
#we have tried here fixing the console server using better discovering logs also as well as added error handling to ensure we provide the user a smooth experience
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

STATE_HOME = "home"
STATE_DISCOVERING = "discovering"
STATE_ROOM_SELECT = "room_select"
STATE_CONNECTING = "connecting"
STATE_LOBBY = "lobby"
STATE_PLAYING = "playing"

DISCOVERY_PORT = 50001
TCP_PORT = 50000
PLAYER_SIZE = 40

# Discover rooms
def discover_rooms(timeout=1.5):
    logger.info("🔍 Starting room discovery (timeout: %.1fs)...", timeout)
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
            logger.info("✓ Found room: %s (Host: %s, Players: %d)", 
                       info.get('code', 'Unknown'), addr[0], info.get('players', 0))
        except:
            pass
    
    logger.info("✓ Discovery complete - %d room(s) found", len(found))
    return found

class Client:
    def __init__(self):
        self.sock = None
        self.players = []
        self.running = True
        self.connected = False
        self.room = None
        self.id = None
        self.prev_player_count = 0
        logger.info("🎮 Client initialized")

    def connect(self, host):
        logger.info("📡 Attempting to connect to server at %s:%d...", host, TCP_PORT)
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, TCP_PORT))
            logger.info("✓ Connected to server %s", host)
            threading.Thread(target=self.recv_loop, daemon=True).start()
        except Exception as e:
            logger.error("✗ Connection failed: %s", str(e))
            raise

    def recv_loop(self):
        buf = b""
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    logger.warning("⚠ Server disconnected")
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line.decode())
                    if msg["type"] == "welcome":
                        self.id = msg["id"]
                        self.room = msg.get("room")
                        self.connected = True
                        logger.info("✓ Joined room '%s' with player ID: %s", self.room, self.id)
                    elif msg["type"] == "state":
                        current_count = len(msg.get("players", []))
                        if current_count != self.prev_player_count:
                            logger.info("👥 Player count: %d", current_count)
                            self.prev_player_count = current_count
                            # Log player joins/leaves
                            new_players = set(p["id"] for p in msg.get("players", []))
                            old_players = set(p["id"] for p in self.players)
                            joined = new_players - old_players
                            left = old_players - new_players
                            if joined:
                                for pid in joined:
                                    logger.info("➕ Player joined: %s", pid)
                            if left:
                                for pid in left:
                                    logger.info("➖ Player left: %s", pid)
                        self.players = msg["players"]
            except json.JSONDecodeError as e:
                logger.error("✗ JSON decode error: %s", str(e))
            except Exception as e:
                logger.error("✗ Recv loop error: %s", str(e))
                break

    def send_input(self, dx, dy):
        msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except Exception as e:
            logger.error("✗ Failed to send input: %s", str(e))

# ---------------------- PYGAME LOOP ----------------------
pygame.init()
screen = pygame.display.set_mode((1000, 700))
pygame.display.set_caption("PatchFest Multiplayer Racer")
clock = pygame.time.Clock()
font = pygame.font.Font(None, 28)
font_large = pygame.font.Font(None, 48)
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
        logger.info("✓ Loaded background image: %s", image_path)
    except Exception as e:
        logger.error("✗ Failed to load background image: %s", str(e))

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

class Button:
    def __init__(self, x, y, width, height, text, color, hover_color):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.is_hovered = False
    
    def draw(self, screen, font):
        color = self.hover_color if self.is_hovered else self.color
        pygame.draw.rect(screen, color, self.rect)
        pygame.draw.rect(screen, (255, 255, 255), self.rect, 2)
        text_surf = font.render(self.text, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
    
    def is_clicked(self, pos):
        return self.rect.collidepoint(pos)
    
    def update(self, pos):
        self.is_hovered = self.rect.collidepoint(pos)

client = Client()
logger.info("🎮 PatchFest Multiplayer Racer starting...")
logger.info("═" * 50)
current_state = STATE_HOME
discovered_rooms = []
selected_room_idx = 0
start_button = None
back_button = None
join_room_btn = None
create_room_btn = None

running = True
while running:
    dx = dy = 0
    mouse_pos = pygame.mouse.get_pos()
    
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False
        elif e.type == pygame.KEYDOWN:
            if current_state == STATE_HOME:
                if e.key == pygame.K_j:  # J for Join Room
                    logger.info("🎯 User selected: Join Room")
                    current_state = STATE_DISCOVERING
                elif e.key == pygame.K_c:  # C for Create Room
                    logger.info("🎯 User selected: Create Room")
                    current_state = STATE_DISCOVERING
            elif current_state == STATE_ROOM_SELECT:
                if e.key == pygame.K_UP:
                    selected_room_idx = (selected_room_idx - 1) % len(discovered_rooms)
                elif e.key == pygame.K_DOWN:
                    selected_room_idx = (selected_room_idx + 1) % len(discovered_rooms)
                elif e.key == pygame.K_RETURN and discovered_rooms:
                    current_state = STATE_CONNECTING
                    room = discovered_rooms[selected_room_idx]
                    client.connect(room["host"])
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if current_state == STATE_HOME:
                if join_room_btn and join_room_btn.is_clicked(mouse_pos):
                    current_state = STATE_DISCOVERING
                elif create_room_btn and create_room_btn.is_clicked(mouse_pos):
                    current_state = STATE_DISCOVERING
            elif current_state == STATE_ROOM_SELECT and start_button and start_button.is_clicked(mouse_pos):
                if discovered_rooms:
                    room = discovered_rooms[selected_room_idx]
                    logger.info("🎮 Joining room: %s", room.get("code", "Unknown"))
                    current_state = STATE_CONNECTING
                    client.connect(room["host"])
            elif current_state == STATE_PLAYING and back_button and back_button.is_clicked(mouse_pos):
                logger.info("🏠 Returning to home screen")
                current_state = STATE_HOME
                client.running = False
                if client.sock:
                    client.sock.close()
                logger.info("📡 Disconnected from server")
                client = Client()

    # State: Home Screen
    if current_state == STATE_HOME:
        screen.blit(bg_surf, (0, 0))
        title = font_large.render("PatchFest Multiplayer Racer", True, (255, 255, 0))
        screen.blit(title, (screen.get_width() // 2 - title.get_width() // 2, 100))
        
        subtitle = font.render("Welcome to the Game", True, (200, 200, 200))
        screen.blit(subtitle, (screen.get_width() // 2 - subtitle.get_width() // 2, 200))
        
        # Join Room button
        join_room_btn = Button(
            screen.get_width() // 2 - 220,
            350,
            200,
            60,
            "Join Room",
            (0, 100, 200),
            (0, 150, 255)
        )
        join_room_btn.update(mouse_pos)
        join_room_btn.draw(screen, font)
        
        # Create Room button
        create_room_btn = Button(
            screen.get_width() // 2 + 20,
            350,
            200,
            60,
            "Create Room",
            (100, 100, 0),
            (150, 150, 0)
        )
        create_room_btn.update(mouse_pos)
        create_room_btn.draw(screen, font)
        
        hint = font.render("Press J to Join or C to Create (keyboard shortcuts)", True, (150, 150, 150))
        screen.blit(hint, (screen.get_width() // 2 - hint.get_width() // 2, 500))

    # State: Discovering rooms
    if current_state == STATE_DISCOVERING:
        discovered_rooms = discover_rooms()
        if discovered_rooms:
            current_state = STATE_ROOM_SELECT
            selected_room_idx = 0
        else:
            current_state = STATE_ROOM_SELECT
            discovered_rooms = []

    # State: Room Selection
    if current_state == STATE_ROOM_SELECT:
        screen.blit(bg_surf, (0, 0))
        title = font_large.render("Select a Room", True, (255, 255, 255))
        screen.blit(title, (screen.get_width() // 2 - title.get_width() // 2, 50))
        
        if discovered_rooms:
            for i, room in enumerate(discovered_rooms):
                color = (255, 255, 0) if i == selected_room_idx else (200, 200, 200)
                text = font.render(f"Room: {room.get('code', 'Unknown')} - Players: {room.get('players', 0)}", True, color)
                screen.blit(text, (100, 150 + i * 40))
            hint = font.render("UP/DOWN to select, ENTER to join or click button", True, (150, 150, 150))
            screen.blit(hint, (100, 150 + len(discovered_rooms) * 40 + 40))
            
            # Create and draw Start Game button
            start_button = Button(
                screen.get_width() // 2 - 100,
                150 + len(discovered_rooms) * 40 + 100,
                200,
                50,
                "Start Game",
                (0, 150, 0),
                (0, 200, 0)
            )
            start_button.update(mouse_pos)
            start_button.draw(screen, font)
        else:
            no_rooms = font.render("No rooms found. Server may be offline.", True, (255, 100, 100))
            screen.blit(no_rooms, (screen.get_width() // 2 - no_rooms.get_width() // 2, 300))

    # State: Connecting
    elif current_state == STATE_CONNECTING:
        screen.blit(bg_surf, (0, 0))
        connecting_text = font_large.render("Connecting...", True, (255, 255, 0))
        screen.blit(connecting_text, (screen.get_width() // 2 - connecting_text.get_width() // 2, 300))
        if client.connected:
            current_state = STATE_PLAYING

    # State: Lobby (optional - could skip to playing)
    elif current_state == STATE_LOBBY:
        screen.blit(bg_surf, (0, 0))
        lobby_text = font_large.render("Lobby", True, (0, 255, 0))
        screen.blit(lobby_text, (screen.get_width() // 2 - lobby_text.get_width() // 2, 300))
        room_info = font.render(f"Room: {client.room}", True, (200, 200, 200))
        screen.blit(room_info, (screen.get_width() // 2 - room_info.get_width() // 2, 400))
        current_state = STATE_PLAYING

    # State: Playing
    elif current_state == STATE_PLAYING:
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]: dx = -5
        if keys[pygame.K_RIGHT]: dx = 5
        if keys[pygame.K_UP]: dy = -5
        if keys[pygame.K_DOWN]: dy = 5

        client.send_input(dx, dy)

        # draw gameplay
        screen.blit(bg_surf, (0, 0))
        sw, sh = screen.get_width(), screen.get_height()
        for p in client.players:
            p["x"] = int(max(0, min(p.get("x", 0), sw - PLAYER_SIZE)))
            p["y"] = int(max(0, min(p.get("y", 0), sh - PLAYER_SIZE)))
            # Highlight local player
            if getattr(client, "id", None) is not None and p.get("id") == client.id:
                glow_surf = pygame.Surface((PLAYER_SIZE + 20, PLAYER_SIZE + 20), pygame.SRCALPHA)
                pygame.draw.ellipse(glow_surf, (255, 255, 0, 100), glow_surf.get_rect())
                screen.blit(glow_surf, (p["x"] - 10, p["y"] - 10))
                pygame.draw.rect(screen, (0, 255, 100), (p["x"], p["y"], PLAYER_SIZE, PLAYER_SIZE))
                pygame.draw.rect(screen, (255, 255, 0), (p["x"], p["y"], PLAYER_SIZE, PLAYER_SIZE), 3)
            else:
                pygame.draw.rect(screen, (0, 255, 0), (p["x"], p["y"], PLAYER_SIZE, PLAYER_SIZE))

        # render overlay text
        placed_overlays = []
        text_surf = font.render(OVERLAY_TEXT, True, (255, 255, 255))
        text_rect = text_surf.get_rect()
        sx, sy = choose_overlay_position(screen.get_rect(), (text_rect.width, text_rect.height), client.players, placed_overlays)
        bg_w = text_rect.width + OVERLAY_PADDING * 2
        bg_h = text_rect.height + OVERLAY_PADDING * 2
        bg_surf_text = pygame.Surface((bg_w, bg_h), pygame.SRCALPHA)
        bg_surf_text.fill((0, 0, 0, 180))
        screen.blit(bg_surf_text, (sx - OVERLAY_PADDING, sy - OVERLAY_PADDING))
        screen.blit(text_surf, (sx, sy))
        placed_overlays.append(pygame.Rect(sx - OVERLAY_PADDING, sy - OVERLAY_PADDING, bg_w, bg_h))

        # draw FPS
        fps_surf = font.render(f"{clock.get_fps():.1f} FPS", True, (255, 255, 0))
        fps_rect = fps_surf.get_rect(topright=(screen.get_width() - 10, 10))
        fps_bg = pygame.Surface((fps_rect.width + 6, fps_rect.height + 6), pygame.SRCALPHA)
        fps_bg.fill((0, 0, 0, 150))
        screen.blit(fps_bg, (fps_rect.x - 3, fps_rect.y - 3))
        screen.blit(fps_surf, fps_rect)

        # Create and draw Back button
        back_button = Button(
            10,
            10,
            80,
            40,
            "Back",
            (150, 0, 0),
            (200, 0, 0)
        )
        back_button.update(mouse_pos)
        back_button.draw(screen, font)

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
if client.sock:
    client.sock.close()


