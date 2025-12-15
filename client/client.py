import socket
import threading
import json
import pygame
import time

DISCOVERY_PORT = 50001
TCP_PORT = 50000

# ---------------- UDP DISCOVERY ----------------
def discover_rooms(timeout=2):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.5)

    start = time.time()
    while time.time() - start < timeout:
        try:
            sock.sendto(b"DISCOVER_ROOM", ("127.0.0.1", DISCOVERY_PORT))
            data, _ = sock.recvfrom(1024)
            return [json.loads(data.decode())]
        except:
            pass

    sock.close()
    return []

# ---------------- CLIENT ----------------
class Client:
    def __init__(self):
        self.room_code = None
        self.players = []
        self.running = True
        self.sock = None

    def connect(self, host, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, port))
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
                        self.room_code = msg["room_code"]

                    elif msg["type"] == "state":
                        self.players = msg["players"]
            except:
                break

    def send_input(self, dx, dy):
        try:
            self.sock.sendall(json.dumps({"dx": dx, "dy": dy}).encode() + b"\n")
        except:
            pass

# ---------------- PYGAME ----------------
pygame.init()
screen = pygame.display.set_mode((1000, 700))
pygame.display.set_caption("Multiplayer Car Game")
clock = pygame.time.Clock()
font = pygame.font.SysFont(None, 36)

# Load car sprite
car_img = pygame.image.load("car.png").convert_alpha()
car_img = pygame.transform.scale(car_img, (40, 40))

client = Client()

rooms = discover_rooms()
if rooms:
    room = rooms[0]
    client.connect(room["host"], room["tcp_port"])
else:
    print("No rooms found")

# ---------------- GAME LOOP ----------------
running = True
while running:
    screen.fill((30, 30, 30))

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    dx = dy = 0
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]: dx = -5
    if keys[pygame.K_RIGHT]: dx = 5
    if keys[pygame.K_UP]: dy = -5
    if keys[pygame.K_DOWN]: dy = 5

    client.send_input(dx, dy)

    # Draw room code
    if client.room_code:
        txt = font.render(f"Room Code: {client.room_code}", True, (255,255,255))
        screen.blit(txt, (20, 20))

    # Draw players as cars
    for p in client.players:
        screen.blit(car_img, (p["x"], p["y"]))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
