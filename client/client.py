import socket
import threading
import json
import pygame
import time

DISCOVERY_PORT = 50001
TCP_PORT = 50000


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
        self.status = "Searching for rooms..."
        self.room_code = ""
        self.disconnected = False

    def connect(self, host):
        try:
            self.status = "Connecting..."
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, TCP_PORT))
            self.status = "Connected!"
            threading.Thread(target=self.recv_loop, daemon=True).start()
        except:
            self.status = "Disconnected from server"
            self.disconnected = True

    def recv_loop(self):
        buf = b""
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    self.status = "Disconnected from server"
                    self.disconnected = True
                    self.running = False
                    break

                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line.decode())

                    if msg["type"] == "welcome":
                        self.id = msg["id"]
                        self.room_code = msg.get("room_code", "")

                    elif msg["type"] == "state":
                        self.players = msg["players"]

            except:
                self.status = "Disconnected from server"
                self.disconnected = True
                self.running = False
                break

        try:
            if self.sock:
                self.sock.close()
        except:
            pass

    def send_input(self, dx, dy):
        if self.disconnected:
            return
        try:
            msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
            self.sock.sendall(msg.encode())
        except:
            self.status = "Disconnected from server"
            self.disconnected = True


pygame.init()
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()
font = pygame.font.SysFont(None, 32)

instruction_text = font.render("Use Arrow Keys to Move", True, (255, 255, 255))

client = Client()

rooms = discover_rooms()
if rooms:
    client.room_code = rooms[0].get("room_code", "")
    client.connect(rooms[0]["host"])
else:
    client.status = "No rooms found."

running = True
disconnect_time = None

while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False

    if client.disconnected:
        if disconnect_time is None:
            disconnect_time = time.time()
        elif time.time() - disconnect_time > 2:
            running = False

    keys = pygame.key.get_pressed()
    dx = (-5 if keys[pygame.K_LEFT] else 5 if keys[pygame.K_RIGHT] else 0)
    dy = (-5 if keys[pygame.K_UP] else 5 if keys[pygame.K_DOWN] else 0)
    client.send_input(dx, dy)

    screen.fill((80, 0, 0))

    for p in client.players:
        pygame.draw.rect(screen, (0, 255, 0), (p["x"], p["y"], 40, 40))

    screen.blit(font.render(client.status, True, (255, 255, 0)), (15, 50))
    screen.blit(font.render(f"Room: {client.room_code}", True, (0, 200, 255)), (780, 15))
    screen.blit(font.render(f"FPS: {int(clock.get_fps())}", True, (255, 255, 255)), (15, 80))
    screen.blit(instruction_text, (15, 120))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
