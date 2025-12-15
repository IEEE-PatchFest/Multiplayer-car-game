import socket
import threading
import json
import pygame
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S"
)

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
            logging.info(f"Room discovered from {addr}")
        except Exception:
            pass

    return found


class Client:
    def __init__(self):
        self.sock = None
        self.players = []
        self.running = True
        self.status = "Searching for rooms..."
        self.room_code = ""
        self.id = None

    def connect(self, host):
        try:
            self.status = "Connecting..."
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, TCP_PORT))
            self.status = "Connected!"
            logging.info(f"Connected to server {host}:{TCP_PORT}")
            threading.Thread(target=self.recv_loop, daemon=True).start()
        except Exception as e:
            logging.error(f"Connection error: {e}")
            self.status = "Connection failed"

    def recv_loop(self):
        buf = b""
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    logging.warning("Server disconnected")
                    break

                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line.decode())

                    if msg["type"] == "welcome":
                        self.id = msg["id"]
                        self.room_code = msg.get("room_code", "")
                        logging.info(f"Joined room {self.room_code} as player {self.id}")

                    elif msg["type"] == "state":
                        prev_count = len(self.players)
                        self.players = msg["players"]
                        new_count = len(self.players)

                        if new_count > prev_count:
                            logging.info(f"Player joined | Count: {new_count}")
                        elif new_count < prev_count:
                            logging.info(f"Player left | Count: {new_count}")

            except Exception as e:
                logging.error(f"Receive error: {e}")
                break

    def send_input(self, dx, dy):
        msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except Exception as e:
            logging.error(f"Send error: {e}")


pygame.init()
pygame.display.set_caption("PatchFest Multiplayer Racer")
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()

font = pygame.font.SysFont(None, 32)
instruction_text = font.render("Use Arrow Keys to Move", True, (255, 255, 255))

client = Client()
logging.info("Searching for rooms")

rooms = discover_rooms()
if rooms:
    logging.info(f"Rooms found: {rooms}")
    client.room_code = rooms[0].get("room_code", "")
    client.connect(rooms[0]["host"])
else:
    logging.warning("No rooms found")
    client.status = "No rooms found."

running = True
while running:
    dx = dy = 0
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            logging.info("Client closed")
            running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]: dx = -5
    if keys[pygame.K_RIGHT]: dx = 5
    if keys[pygame.K_UP]: dy = -5
    if keys[pygame.K_DOWN]: dy = 5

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
logging.info("Client shutdown complete")
