import socket
import threading
import json
import pygame
import time

DISCOVERY_PORT = 50001
TCP_PORT = 50000

ROAD_WIDTH = 360
LANE_COUNT = 3
LANE_WIDTH = ROAD_WIDTH // LANE_COUNT

ROAD_COLOR = (100, 100, 100)
LANE_LINE_COLOR = (200, 200, 200)
GRASS_COLOR = (40, 150, 40)
PLAYER_COLOR = (0, 300, 0)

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
def road_x(screen_width):
    return (screen_width - ROAD_WIDTH) // 2

def lane_center_x(lane, screen_width):
    return road_x(screen_width) + lane * LANE_WIDTH + LANE_WIDTH // 2

def draw_dashed_line(surface, color, x, height, dash=20):
    y = 0
    while y < height:
        pygame.draw.line(surface, color, (x, y), (x, y + dash), 2)
        y += dash * 2

def draw_road(surface):
    w, h = surface.get_size()
    rx = road_x(w)

    pygame.draw.rect(surface, ROAD_COLOR, (rx, 0, ROAD_WIDTH, h))

    for i in range(1, LANE_COUNT):
        lx = rx + i * LANE_WIDTH
        draw_dashed_line(surface, LANE_LINE_COLOR, lx, h)


# ---------------------- PYGAME LOOP ----------------------
pygame.init()
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()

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
    if keys[pygame.K_LEFT]: dx = -5
    if keys[pygame.K_RIGHT]: dx = 5
    if keys[pygame.K_UP]: dy = -5
    if keys[pygame.K_DOWN]: dy = 5

    client.send_input(dx, dy)

    # draw
    screen.fill((30, 30, 30))
    for p in client.players:
        pygame.draw.rect(screen, (0,255,0), (p["x"], p["y"], 40, 40))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False

screen.fill((30, 120, 30))
draw_road(screen)

for i, p in enumerate(client.players):
    lane = i % LANE_COUNT
    x = lane_center_x(lane, screen.get_width()) - 20
    y = p["y"]

    pygame.draw.rect(screen, (0, 255, 0), (x, y, 40, 40))
