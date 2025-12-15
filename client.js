const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');
canvas.width = 1000;
canvas.height = 700;

let players = [];
let myId = null;
let ws = new WebSocket('ws://localhost:50000'); // Assuming WebSocket for simplicity; adjust if using TCP

ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === 'welcome') {
        myId = msg.id;
    } else if (msg.type === 'state') {
        players = msg.players;
    }
};

document.addEventListener('keydown', (e) => {
    let dx = 0, dy = 0;
    if (e.key === 'ArrowLeft') dx = -5;
    if (e.key === 'ArrowRight') dx = 5;
    if (e.key === 'ArrowUp') dy = -5;
    if (e.key === 'ArrowDown') dy = 5;
    if (dx || dy) {
        ws.send(JSON.stringify({ dx, dy }));
    }
});

function render() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    // Draw players (assuming simple circles, centered to avoid overlap with top-left text)
    players.forEach(player => {
        ctx.beginPath();
        ctx.arc(player.x, player.y, 20, 0, Math.PI * 2);
        ctx.fillStyle = player.id === myId ? 'blue' : 'red';
        ctx.fill();
        ctx.stroke();
    });
    
    // Draw overlay text consistently in top-left, avoiding player area (players start at 500,350)
    ctx.fillStyle = 'black';
    ctx.font = '20px Arial';
    ctx.fillText('Use Arrow Keys to Move', 10, 30);
    
    requestAnimationFrame(render);
}

render();
