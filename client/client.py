import socket
import threading
import json
import pygame
import time
import numpy as np
DISCOVERY_PORT = 50001
TCP_PORT = 50000

# Discover rooms
def discover_rooms(timeout=2):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.5)

    found = []
    start = time.time()

    while time.time() - start < timeout:
        try:
            sock.sendto(b"DISCOVER_ROOM", ("127.0.0.1", DISCOVERY_PORT))
            data, addr = sock.recvfrom(1024)
            info = json.loads(data.decode())
            found.append(info)
            break  # stop once found

        except socket.timeout:
            pass  # normal, keep trying

        except ConnectionResetError:
            pass  # 🔑 WINDOWS UDP QUIRK — ignore safely

    sock.close()
    return found



class Client:
    def __init__(self):
        self.room_code = None

        self.sock = None
        self.players = []
        self.running = True

    def connect(self, host,port):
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
font = pygame.font.SysFont(None, 36)
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()

client = Client()

rooms = discover_rooms()
if rooms:
    room = rooms[0]
    client.room_code = room["room_code"]  # ✅ STORE IT
    client.connect(room["host"], room["tcp_port"])

    pygame.display.set_caption(
        f"Multiplayer Car Game - Room {room['room_code']}"
    )
    
else:
    print("No rooms found.")
    pygame.display.set_caption("Multiplayer Car Game (not connected)")

running = True
while running:
    screen.fill((30, 30, 30))
    if client.room_code:
        text = font.render(f"Room Code: {client.room_code}", True, (255, 255, 255))
        screen.blit(text, (20, 20))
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
    
    for p in client.players:
        pygame.draw.rect(screen, (0,255,0), (p["x"], p["y"], 40, 40))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
