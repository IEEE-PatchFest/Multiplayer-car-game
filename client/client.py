import socket
import threading
import json
import pygame
import time


DISCOVERY_PORT = 50001
TCP_PORT = 50000
pygame.display.set_caption('PatchFest Multiplayer Racer')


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
font = pygame.font.SysFont(None, 24)
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()

# ---- precompute gradient background (fast: one Surface blit per frame) ----
WIDTH, HEIGHT = screen.get_size()
background = pygame.Surface((WIDTH, HEIGHT))

top_color = (80, 80, 140)
bottom_color = (120, 120, 180)


for y in range(HEIGHT):
    t = y / HEIGHT
    r = int(top_color[0] + (bottom_color[0] - top_color[0]) * t)
    g = int(top_color[1] + (bottom_color[1] - top_color[1]) * t)
    b = int(top_color[2] + (bottom_color[2] - top_color[2]) * t)
    pygame.draw.line(background, (r, g, b), (0, y), (WIDTH, y))
# ---------------------------------------------------------------------------

client = Client()

rooms = discover_rooms()
if rooms:
    print("Found rooms:", rooms)
    client.connect(rooms[0]["host"])   # auto-join first found
else:
    print("No rooms found.")

running = True
while running:
    dx = dy = 0
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        dx = -5
    if keys[pygame.K_RIGHT]:
        dx = 5
    if keys[pygame.K_UP]:
        dy = -5
    if keys[pygame.K_DOWN]:
        dy = 5

    client.send_input(dx, dy)

    # ----- draw -----
    # draw gradient background behind everything
    screen.blit(background, (0, 0))

    # players
    for p in client.players:
        pygame.draw.rect(screen, (0, 255, 0), (p["x"], p["y"], 40, 40))

    # text overlay
    text = font.render("Use Arrow Keys to Move", True, (255, 255, 255))
    text.set_alpha(100)
    screen.blit(text, (10, 10))

    # FPS
    fps_text = font.render(f"FPS: {clock.get_fps():.2f}", True, (255, 255, 255))
    fps_text.set_alpha(100)
    screen.blit(fps_text, (screen.get_width() - fps_text.get_width() - 10, 10))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
