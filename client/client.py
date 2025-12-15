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
        self.id = None

    def connect(self, host):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(3)
            self.sock.connect((host, TCP_PORT))
            self.sock.settimeout(None)
            threading.Thread(target=self.recv_loop, daemon=True).start()
            return True
        except Exception as e:
            print("Connect error:", e)
            return False

    def recv_loop(self):
        buf = b""
        while self.running:
            try:
                if not self.sock: break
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
        self.running = False

    def send_input(self, dx, dy):
        if self.sock is None: return
        msg = json.dumps({"dx": dx, "dy": dy}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except:
            pass

    def close(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except:
                pass


def show_popup(screen, message):
    font = pygame.font.Font(None, 40)
    
    # Popup Loop
    while True:
        # Draw background (dimmed)
        overlay = pygame.Surface(screen.get_size())
        overlay.set_alpha(5)
        overlay.fill((0,0,0))
        screen.blit(overlay, (0,0))

        # Draw Box
        cx, cy = screen.get_width() // 2, screen.get_height() // 2
        rect = pygame.Rect(0, 0, 400, 200)
        rect.center = (cx, cy)
        pygame.draw.rect(screen, (50, 0, 0), rect)
        pygame.draw.rect(screen, (255, 255, 255), rect, 2)

        # Text
        text_surf = font.render(message, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=(cx, cy - 20))
        screen.blit(text_surf, text_rect)

        hint = font.render("Click or Press Key to Return", True, (200, 200, 200))
        hint_rect = hint.get_rect(center=(cx, cy + 40))
        screen.blit(hint, hint_rect)

        pygame.display.flip()

        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "QUIT"
            if event.type == pygame.MOUSEBUTTONDOWN or event.type == pygame.KEYDOWN:
                return "OK"
        
        pygame.time.delay(50)


def main():
    pygame.init()
    screen = pygame.display.set_mode((1000, 700))
    pygame.display.set_caption("Multiplayer Car Game")
    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 50)

    client = None
    state = "MENU" # MENU or GAME

    running = True
    while running:
        
        # ---------------- MENU STATE ----------------
        if state == "MENU":
            screen.fill((30, 30, 30))
            
            # Title
            title = font.render("Car Game", True, (0, 255, 255))
            screen.blit(title, (400, 100))

            # Join Button
            mx, my = pygame.mouse.get_pos()
            btn_rect = pygame.Rect(350, 300, 300, 80)
            
            if btn_rect.collidepoint(mx, my):
                pygame.draw.rect(screen, (0, 200, 0), btn_rect)
            else:
                pygame.draw.rect(screen, (0, 150, 0), btn_rect)
            
            btn_text = font.render("JOIN GAME", True, (255, 255, 255))
            text_rect = btn_text.get_rect(center=btn_rect.center)
            screen.blit(btn_text, text_rect)

            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if btn_rect.collidepoint(event.pos):
                        # Draw Searching...
                        screen.fill((30, 30, 30))
                        msg = font.render("Searching...", True, (255, 255, 0))
                        screen.blit(msg, (400, 300))
                        pygame.display.flip()
                        
                        rooms = discover_rooms()
                        if not rooms:
                            res = show_popup(screen, "No rooms found!")
                            if res == "QUIT": running = False
                        else:
                            # Try connecting
                            host = rooms[0]["host"]
                            new_client = Client()
                            if new_client.connect(host):
                                client = new_client
                                state = "GAME"
                            else:
                                res = show_popup(screen, "Connection Failed!")
                                if res == "QUIT": running = False
        
        # ---------------- GAME STATE ----------------
        elif state == "GAME":
            if not client.running:
                res = show_popup(screen, "Disconnected!")
                if res == "QUIT": running = False
                state = "MENU"
                client = None
                continue

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

            # Input
            keys = pygame.key.get_pressed()
            dx = 0
            dy = 0
            if keys[pygame.K_LEFT]: dx = -5
            if keys[pygame.K_RIGHT]: dx = 5
            if keys[pygame.K_UP]: dy = -5
            if keys[pygame.K_DOWN]: dy = 5
            client.send_input(dx, dy)

            # Draw
            screen.fill((30, 30, 30))
            for p in client.players:
                rect = (p["x"], p["y"], 40, 40)
                pygame.draw.rect(screen, (0, 255, 0), rect)
            
            pygame.display.flip()


        clock.tick(60)

    if client:
        client.close()
    pygame.quit()

if __name__ == "__main__":
    main()
