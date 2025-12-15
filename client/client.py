import socket
import threading
import json
import pygame
import time

DISCOVERY_PORT = 50001
TCP_PORT = 50000

# Discover rooms
def discover_rooms(timeout=1.5):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.4)

    found = {}
    start = time.time()

    while time.time() - start < timeout:
        sock.sendto(b"DISCOVER_ROOM", ("<broadcast>", DISCOVERY_PORT))
        try:
            data, addr = sock.recvfrom(1024)
            info = json.loads(data.decode())

            key = (info["room_code"], info["host"], info["tcp_port"])
            found[key] = info

        except:
            pass

    return list(found.values())


class Client:
    def __init__(self):
        self.sock = None
        self.players = []
        self.running = True
        self.state = "lobby"
        self.rooms = []
        self.selected_room = None
        self.id = None
        self.room_code_input = ""

    def connect(self, host):
        self.state = "connecting"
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
                        self.state = "game"
                    elif msg["type"] == "state":
                        self.players = msg["players"]
            except:
                break

    def send_input(self, dx, dy):
        if self.state != "game":
            return
        msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except:
            pass

# ---------------------- PYGAME LOOP ----------------------
pygame.init()
screen = pygame.display.set_mode((1000, 700))
clock = pygame.time.Clock()

client = Client()

client.rooms = discover_rooms()

font = pygame.font.SysFont(None, 28)
small_font = pygame.font.SysFont(None, 22)


running = True
while running:
    dx = dy = 0
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False
        if client.state == "lobby":
            if e.type == pygame.MOUSEBUTTONDOWN:
                mx, my = e.pos

                if 800 <= mx <= 950 and 50 <= my <= 80:
                    client.rooms = discover_rooms()

                y = 140
                for room in client.rooms:
                    if 100 <= mx <= 600 and y <= my <= y + 30:
                        client.connect(room["host"])
                        break
                    y += 40

            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_BACKSPACE:
                    client.room_code_input = client.room_code_input[:-1]
                elif e.key == pygame.K_RETURN:
                    for room in client.rooms:
                        if room.get("room_code") == client.room_code_input.upper():
                            client.connect(room["host"])
                            break
                else:
                    if len(client.room_code_input) < 4 and e.unicode.isalnum():
                        client.room_code_input += e.unicode.upper()

    if client.state == "game":
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]: dx = -5
        if keys[pygame.K_RIGHT]: dx = 5
        if keys[pygame.K_UP]: dy = -5
        if keys[pygame.K_DOWN]: dy = 5
        client.send_input(dx, dy)

    # draw
    screen.fill((30, 30, 30))
    if client.state == "lobby":
        title = font.render("Available Rooms", True, (255, 255, 255))
        screen.blit(title, (100, 50))

        pygame.draw.rect(screen, (70, 70, 70), (800, 50, 150, 30))
        screen.blit(small_font.render("Refresh", True, (255, 255, 255)), (840, 55))

        y = 140
        for room in client.rooms:
            pygame.draw.rect(screen, (50, 50, 50), (100, y, 500, 30))
            txt = small_font.render(
                f"Room {room.get('room_code','????')} @ {room['host']}",
                True, (255, 255, 255)
            )
            screen.blit(txt, (110, y + 5))
            y += 40

        code_label = small_font.render("Enter Room Code:", True, (200, 200, 200))
        screen.blit(code_label, (100, y + 20))
        pygame.draw.rect(screen, (50, 50, 50), (260, y + 15, 120, 30))
        code_text = font.render(client.room_code_input, True, (255, 255, 255))
        screen.blit(code_text, (270, y + 18))

        hint = small_font.render(
            "Click a room or type code + Enter",
            True, (180, 180, 180)
        )
        screen.blit(hint, (100, y + 60))
    elif client.state == "game":
        for p in client.players:
            pygame.draw.rect(screen, (0,255,0), (p["x"], p["y"], 40, 40))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
client.running = False
