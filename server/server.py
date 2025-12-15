import socket
import threading
import json
import time
import random
import string

TCP_PORT = 50000
DISCOVERY_PORT = 50001
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
PLAYER_SIZE = 40
OBSTACLE_SIZE = 50
OBSTACLE_COUNT = 8
SPAWN_X = 500
SPAWN_Y = 350
SPAWN_SAFE_RADIUS = 120

def room_code():
    return ''.join(random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))

class RoomServer:
    def __init__(self):
        self.code = room_code()
        self.clients = {}  # conn -> {"id": str, "x": int, "y": int}
        self.obstacles = []
        self.running = True
        self.spawn_obstacles()

    def start(self):
        print(f"[SERVER] Room created. Code: {self.code}")
        threading.Thread(target=self.discovery_loop, daemon=True).start()
        threading.Thread(target=self.tcp_loop, daemon=True).start()
        self.game_loop()

    # UDP discovery
    def discovery_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", DISCOVERY_PORT))

        while self.running:
            try:
                msg, addr = sock.recvfrom(1024)
                if msg.decode() == "DISCOVER_ROOM":
                    reply = {
                        "type": "room",
                        "room_code": self.code,
                        "host": socket.gethostbyname(socket.gethostname()),
                        "tcp_port": TCP_PORT,
                    }
                    sock.sendto(json.dumps(reply).encode(), addr)
            except:
                pass

    # TCP accept
    def tcp_loop(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("", TCP_PORT))
        srv.listen(8)

        while self.running:
            conn, addr = srv.accept()
            pid = f"P{len(self.clients)+1}"
            self.clients[conn] = {
                "id": pid,
                "x": 500,
                "y": 350,
                "score": 0,
                "alive": True
            }

            conn.sendall(json.dumps({"type": "welcome", "id": pid}).encode()+b"\n")
            threading.Thread(target=self.client_receiver, args=(conn,), daemon=True).start()

    # TCP receive loop
    def client_receiver(self, conn):
        buf = b""
        while self.running:
            try:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line.decode())

                    # update only x,y
                    player = self.clients[conn]
                    if not player or not player["alive"]:
                        continue
                    nx = player["x"] + msg.get("dx", 0)
                    ny = player["y"] + msg.get("dy", 0)
                    nx = max(0, min(nx, SCREEN_WIDTH - PLAYER_SIZE))
                    ny = max(0, min(ny, SCREEN_HEIGHT - PLAYER_SIZE))
                    if self.check_collision(nx, ny):
                        player["score"] -= 5
                        player["x"] = 500
                        player["y"] = 350
                    else:
                        player["x"] = nx
                        player["y"] = ny

            except:
                break

        del self.clients[conn]
        conn.close()
    
    def spawn_obstacles(self):
        self.obstacles = []
        while len(self.obstacles) < OBSTACLE_COUNT:
            ox = random.randint(0, SCREEN_WIDTH - OBSTACLE_SIZE)
            oy = random.randint(0, SCREEN_HEIGHT - OBSTACLE_SIZE)
            dx = ox - SPAWN_X
            dy = oy - SPAWN_Y
            distance_sq = dx * dx + dy * dy
            if distance_sq < SPAWN_SAFE_RADIUS * SPAWN_SAFE_RADIUS:
                continue
            self.obstacles.append({
                "x": ox,
                "y": oy
            })


    def check_collision(self, x, y):
        for o in self.obstacles:
            if (
                x < o["x"] + OBSTACLE_SIZE and
                x + PLAYER_SIZE > o["x"] and
                y < o["y"] + OBSTACLE_SIZE and
                y + PLAYER_SIZE > o["y"]
            ):
                return True
        return False
    
    # Broadcast loop
    def game_loop(self):
        while self.running:
            for p in self.clients.values():
                if p["alive"]:
                    p["score"] += 1 / 20
                    if p["score"] <= -10:
                        p["alive"] = False
            state = {
                "type": "state",
                "players": list(self.clients.values()),
                "obstacles": self.obstacles
            }
            data = json.dumps(state).encode() + b"\n"

            for conn in list(self.clients.keys()):
                try:
                    conn.sendall(data)
                except:
                    del self.clients[conn]
                    conn.close()

            time.sleep(1/20)

if __name__ == "__main__":
    RoomServer().start()
