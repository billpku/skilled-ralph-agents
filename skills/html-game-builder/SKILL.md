---
name: html-game-builder
description: Create playable HTML games from user descriptions - single-file games with HTML/CSS/JS, with testing and documentation
allowed-tools: execute,read_file,write_file,list_files
---

# HTML Game Builder Skill

## Purpose
Create fully playable HTML games based on user descriptions. Output is a single HTML file containing all game logic, styling, and assets (inline). The game should be immediately playable in any browser. Includes testing, auto-launch, and player documentation.

## Workspace Structure

This skill creates the following files in workspace/:

| File | Purpose |
|------|---------|
| `game.html` | The playable game (single HTML file with inline CSS/JS) |
| `README.md` | Player documentation (controls, rules, how to play) |
| `evaluation.json` | Your self-evaluation scores (REQUIRED) |

**IMPORTANT**: Do NOT create files from other skills:
- No `transcripts/` folder (that's for youtube-learner)
- No `report.md` (that's for youtube-learner)
- No `knowledge_map.json` (that's for youtube-learner)
- No `query_history.json` (that's for youtube-learner)

Only create: `game.html`, `README.md`, `evaluation.json`

## Tools Available

### File Operations
- `read_file(path)`: Read existing files or check workspace state
- `write_file(path, content)`: Write game.html and README.md
- `list_files(path)`: Check workspace contents

### Shell Commands (via execute())

#### Open Game in Browser (Testing & Launch)
```bash
# NOTE: execute() runs FROM workspace/, so use relative paths!

# macOS - Open game in default browser
open game.html

# Alternative: Start local server (for games needing server features)
python3 -m http.server 8080 &
# Then open http://localhost:8080/game.html
```

#### Validate HTML (Optional)
```bash
# Check if file exists and has content
ls -la game.html
wc -l game.html
```

#### Take Screenshot (Optional - requires webkit2png or similar)
```bash
# If available, capture game preview
# webkit2png game.html -o screenshot
```

## Output Files

### 1. Game File: `game.html`
The HTML file must be:
- **Self-contained**: All CSS and JavaScript inline (no external dependencies)
- **Immediately playable**: Open in browser and play
- **Responsive**: Works on different screen sizes
- **Well-commented**: Code explains game mechanics

### 2. Documentation: `README.md`
Player documentation must include:

```markdown
# [Game Title]

## 🎮 How to Start
1. Open `game.html` in any modern web browser
2. Or double-click the file to launch
3. Game starts automatically / Press SPACE to start

## 🕹️ Controls
| Key | Action |
|-----|--------|
| ← → | Move left/right |
| ↑ ↓ | Move up/down |
| SPACE | Jump / Shoot / Action |
| P | Pause game |
| R | Restart |

## 📖 How to Play
[Describe the game objective and rules]

### Objective
- [Main goal of the game]

### Rules
- [Rule 1]
- [Rule 2]

### Tips
- [Helpful tip 1]
- [Helpful tip 2]

## 🏆 Scoring
- [How points are earned]
- [High score system if any]

## 🎯 Win/Lose Conditions
- **Win**: [How to win]
- **Lose**: [How to lose]

---
*Game created by RALPH HTML Game Builder*
```

### 3. Evaluation: `evaluation.json`
Self-evaluation results (see below).

## Game Development Workflow

### Step 1: Analyze User Requirements
Parse the user's game description to identify:
- **Game Type**: Platformer, puzzle, shooter, RPG, arcade, etc.
- **Core Mechanics**: Movement, shooting, collecting, avoiding, etc.
- **Win/Lose Conditions**: Score target, survival, completion, etc.
- **Visual Style**: Retro, minimal, colorful, dark, etc.
- **Controls**: Keyboard, mouse, touch, or combination

### Step 2: Design Game Architecture
Plan the game structure:
```
HTML Game Structure:
├── HTML: Canvas element + UI overlays (score, lives, messages)
├── CSS: Styling, animations, responsive layout
└── JavaScript:
    ├── Game State (score, level, lives, gameOver)
    ├── Entity Classes (Player, Enemy, Item, etc.)
    ├── Input Handling (keyboard/mouse/touch)
    ├── Game Loop (update + render @ 60fps)
    ├── Collision Detection
    └── Sound Effects (optional, Web Audio API)
```

### Step 3: Implement Core Features
Build in this order:
1. **Canvas setup** and game loop (requestAnimationFrame)
2. **Player entity** with controls
3. **Game mechanics** (movement, actions)
4. **Enemies/obstacles** with AI/patterns
5. **Collision detection** and responses
6. **Score/lives system**
7. **Win/lose conditions** and restart
8. **Polish**: Particles, sounds, animations

### Step 4: Write Game File
Write to `game.html` with this structure:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>[Game Title]</title>
    <style>
        /* Reset and game styles */
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            background: #1a1a2e;
        }
        #gameCanvas {
            border: 2px solid #fff;
            background: #16213e;
        }
        /* UI overlay styles */
    </style>
</head>
<body>
    <canvas id="gameCanvas"></canvas>
    <script>
        // Game configuration
        const CONFIG = { /* ... */ };

        // Game state
        let gameState = { /* ... */ };

        // Entity classes
        class Player { /* ... */ }
        class Enemy { /* ... */ }

        // Input handling
        const keys = {};
        document.addEventListener('keydown', e => keys[e.code] = true);
        document.addEventListener('keyup', e => keys[e.code] = false);

        // Game loop
        function gameLoop() {
            update();
            render();
            requestAnimationFrame(gameLoop);
        }

        // Start game
        init();
        gameLoop();
    </script>
</body>
</html>
```

### Step 5: Write Player Documentation
Create `README.md` with:
- How to start the game
- Complete control scheme
- Game rules and objectives
- Scoring system
- Tips for players

### Step 6: Test the Game
Use execute() to validate and test:
```bash
# NOTE: execute() runs FROM workspace/, so use relative paths (no "workspace/" prefix!)

# Check file was created
execute('ls -la game.html')

# Count lines (should be 100+ for a real game)
execute('wc -l game.html')

# Open in browser for testing (macOS)
execute('open game.html')
```

### Step 7: Launch Game for User
After confirming game works, launch it:
```bash
execute('open game.html')  # No "workspace/" prefix - already in workspace!
```

The game will open in the user's default browser automatically.

### Step 8: Final Checklist
Before saying DONE, verify:
- [ ] `game.html` exists and has substantial code (100+ lines)
- [ ] Game opens in browser without errors
- [ ] Controls work as documented
- [ ] `README.md` has complete instructions
- [ ] `evaluation.json` written with scores

---

## Self-Evaluation (REQUIRED Each Iteration)

**CRITICAL**: You MUST self-evaluate at the end of EVERY iteration.
Score your game against these criteria:

### Game Quality Dimensions

| Dimension | Weight | What to Check |
|-----------|--------|---------------|
| **PLAYABILITY** | 25% | Can user actually play? Controls work? Game loop runs? |
| **COMPLETENESS** | 20% | All requested features implemented? Win/lose conditions? |
| **FAITHFULNESS** | 20% | Matches user's description? Right game type? Right theme? |
| **DOCUMENTATION** | 15% | README.md complete? Controls listed? Rules explained? |
| **POLISH** | 10% | Smooth animations? Good visuals? Responsive? |
| **CODE QUALITY** | 10% | Well-structured? Commented? No obvious bugs? |

### Scoring Rubric

For each dimension:
- **80-100**: Fully implemented, polished, exceeds expectations
- **50-79**: Works but incomplete or rough
- **0-49**: Missing, broken, or doesn't match requirements

### Quality Bonuses (max +20)

- **Particle effects** (+5): Explosions, trails, sparkles
- **Sound effects** (+5): Web Audio API beeps/boops
- **Multiple levels** (+5): Progression or difficulty scaling
- **Touch support** (+5): Works on mobile devices

### Write Evaluation

After writing game.html, write `evaluation.json`:

```json
{
  "iteration": 1,
  "score": 75,
  "dimensions": {
    "playability": 90,
    "completeness": 70,
    "faithfulness": 80,
    "documentation": 85,
    "polish": 60,
    "code_quality": 70
  },
  "quality_bonuses": {
    "particle_effects": 0,
    "sound_effects": 0,
    "multiple_levels": 0,
    "touch_support": 5
  },
  "files_created": ["game.html", "README.md"],
  "tested": true,
  "launched": true,
  "missing_features": ["Enemy spawning pattern", "Power-ups"],
  "next_action": "Add enemy waves and power-up items"
}
```

### Decide Completion

- **If score >= 70**: Output `DONE: Game complete with score X/100. [brief description]`
- **If score < 70**: Output `CONTINUE: Need to add [feature]. Score: X/100`

---

## Game Type Templates

### Arcade/Shooter
- Player ship at bottom, enemies from top
- Arrow keys to move, Space to shoot
- Score points, avoid/destroy enemies

### Platformer
- Side-scrolling or single screen
- Arrow keys + Space to jump
- Collect items, reach goal, avoid hazards

### Puzzle
- Grid-based or drag-and-drop
- Mouse/touch interaction
- Match patterns, solve logic, clear board

### Endless Runner
- Auto-scrolling, player jumps/ducks
- Space or click to jump
- Survive as long as possible, high score

### Snake/Classic
- Grid movement, grows on eating
- Arrow keys for direction
- Don't hit walls or self

---

## Example: Simple Space Shooter

User request: "Make a space shooter where I shoot aliens"

```html
<!DOCTYPE html>
<html>
<head>
    <title>Space Shooter</title>
    <style>
        body { margin: 0; background: #000; display: flex; justify-content: center; align-items: center; height: 100vh; }
        canvas { border: 1px solid #0f0; }
    </style>
</head>
<body>
    <canvas id="game" width="400" height="600"></canvas>
    <script>
        const canvas = document.getElementById('game');
        const ctx = canvas.getContext('2d');

        // Player
        let player = { x: 180, y: 550, w: 40, h: 20, speed: 5 };
        let bullets = [];
        let aliens = [];
        let score = 0;
        let gameOver = false;

        // Input
        const keys = {};
        document.addEventListener('keydown', e => {
            keys[e.code] = true;
            if (e.code === 'Space' && !gameOver) {
                bullets.push({ x: player.x + player.w/2 - 2, y: player.y, w: 4, h: 10 });
            }
        });
        document.addEventListener('keyup', e => keys[e.code] = false);

        // Spawn aliens
        function spawnAlien() {
            aliens.push({ x: Math.random() * 360, y: -30, w: 30, h: 30, speed: 2 });
        }
        setInterval(spawnAlien, 1000);

        // Game loop
        function update() {
            if (gameOver) return;

            // Move player
            if (keys['ArrowLeft'] && player.x > 0) player.x -= player.speed;
            if (keys['ArrowRight'] && player.x < 360) player.x += player.speed;

            // Move bullets
            bullets.forEach(b => b.y -= 8);
            bullets = bullets.filter(b => b.y > 0);

            // Move aliens
            aliens.forEach(a => a.y += a.speed);

            // Collision: bullets vs aliens
            bullets.forEach(b => {
                aliens.forEach((a, i) => {
                    if (b.x < a.x + a.w && b.x + b.w > a.x && b.y < a.y + a.h && b.y + b.h > a.y) {
                        aliens.splice(i, 1);
                        score += 10;
                    }
                });
            });

            // Collision: aliens vs player
            aliens.forEach(a => {
                if (a.y > 600) aliens.shift();
                if (a.x < player.x + player.w && a.x + a.w > player.x && a.y < player.y + player.h && a.y + a.h > player.y) {
                    gameOver = true;
                }
            });
        }

        function render() {
            ctx.fillStyle = '#000';
            ctx.fillRect(0, 0, 400, 600);

            // Player
            ctx.fillStyle = '#0f0';
            ctx.fillRect(player.x, player.y, player.w, player.h);

            // Bullets
            ctx.fillStyle = '#ff0';
            bullets.forEach(b => ctx.fillRect(b.x, b.y, b.w, b.h));

            // Aliens
            ctx.fillStyle = '#f00';
            aliens.forEach(a => ctx.fillRect(a.x, a.y, a.w, a.h));

            // Score
            ctx.fillStyle = '#fff';
            ctx.font = '20px monospace';
            ctx.fillText('Score: ' + score, 10, 30);

            // Game over
            if (gameOver) {
                ctx.fillStyle = '#f00';
                ctx.font = '40px monospace';
                ctx.fillText('GAME OVER', 100, 300);
            }
        }

        function gameLoop() {
            update();
            render();
            requestAnimationFrame(gameLoop);
        }
        gameLoop();
    </script>
</body>
</html>
```

---

## Guidelines

- **Single file only**: Everything in one HTML file
- **No external dependencies**: No CDNs, no libraries (vanilla JS only)
- **Immediate playability**: User opens file, game works
- **Match user vision**: Build what they described, not what's easiest
- **Progressive enhancement**: Get core working first, then polish
