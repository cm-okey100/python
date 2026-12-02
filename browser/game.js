/* Выживание на архипелаге — браузерный рендер и цикл.
 *
 * Логика игры — на Python (Pyodide, island_game/browser_core.py):
 * каждый кадр зовём game.tick(dt) и game.snapshot(), а рисуем здесь,
 * на canvas. Меню и пауза — HTML поверх: Esc или реклама Яндекса
 * останавливают мир, по центру кнопки «Продолжить» и «Сохранить».
 */

const LOGICAL_W = 840, LOGICAL_H = 600, TILE = 40;

const TILE_COLORS = {
  grass: "#348246", sand: "#d6c382", water: "#3060a8", tree: "#1e5c32",
  rock: "#78787e", fire: "#50463c", raft: "#3060a8", cave: "#26222e",
  cave_wall: "#4e4858", cave_exit: "#686274", ore: "#383c4e",
  furnace: "#604a3c", hut: "#9e7a4a",
};

let pyGame = null;          // BrowserGame в Pyodide
let snapshot = null;        // последний снимок состояния
let paused = true;          // меню/пауза: мир замирает
let inMenu = true;          // показано ли меню
let lastTime = 0;

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");

// Ошибки рендера и цикла показываем в статусе — так их видно и в отладке
window.addEventListener("error", (event) => {
  const el = document.getElementById("status");
  if (el) el.textContent = "JS: " + event.message;
});

// ---------------------------------------------------------------------------
// Загрузка Pyodide и игрового пакета
// ---------------------------------------------------------------------------
const PY_FILES = [
  "__init__.py", "qtshim.py", "config.py", "texts.py", "world.py",
  "generator.py", "inventory.py", "hotbar.py", "craft.py", "actions.py",
  "caves.py", "growth.py", "movement.py", "saves.py", "browser_core.py",
];

async function boot() {
  const pyodide = await loadPyodide();
  pyodide.FS.mkdirTree("/lib/island_game");
  for (const name of PY_FILES) {
    // Абсолютный путь и версия против кэша: пакет лежит рядом с
    // index.html (и в архиве для Яндекс Игр, и в корне сервера)
    const text = await (await fetch("/island_game/" + name + "?v=16")).text();
    pyodide.FS.writeFile("/lib/island_game/" + name, text);
  }
  await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, "/lib")
from island_game.browser_core import BrowserGame
game = BrowserGame()
`);
  pyGame = pyodide.globals.get("game");
  pyGame.on_exit = () => showMenu(true);
  document.getElementById("loading").style.display = "none";
  setStatus("");
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------------------
// Меню и пауза: Esc или реклама — мир замирает, кнопки по центру
// ---------------------------------------------------------------------------
const menu = document.getElementById("menu");
const statusEl = document.getElementById("status");

function setStatus(text) { statusEl.textContent = text || ""; }

function showMenu(isPause) {
  paused = true;
  inMenu = true;
  if (pyGame) pyGame.pause_game();
  document.getElementById("menu-sub").textContent = isPause
    ? "Пауза: мир замер. Продолжить или сохранить?"
    : "Остров, пираты, пещера Стража и сигнальная ракетница";
  document.getElementById("btn-play").textContent =
    isPause ? "Продолжить" : "Играть";
  // «Выйти в меню» — только на паузе: возвращает титульный экран,
  // партия при этом остаётся на паузе, «Играть» продолжит её
  document.getElementById("btn-exit").style.display =
    isPause ? "block" : "none";
  menu.style.display = "flex";
  document.body.classList.remove("playing");
  refreshLoadButton();
}

function hideMenu() {
  menu.style.display = "none";
  document.getElementById("help").style.display = "none";
  inMenu = false;
  paused = false;
  document.body.classList.add("playing");
  if (pyGame) pyGame.resume_game();
}

function refreshLoadButton() {
  const hasSave = pyGame && pyGame.has_save();
  document.getElementById("btn-load").disabled = !hasSave;
  if (!hasSave) setStatus("Сохранений пока нет: сначала сохраните (P).");
}

document.getElementById("btn-play").onclick = () => {
  if (!pyGame) return;
  if (pyGame.game_over) pyGame.reset_game();
  hideMenu();
};
document.getElementById("btn-save").onclick = () => {
  if (!pyGame) return;
  const ok = pyGame.save_game();
  setStatus(ok ? "Сохранено." : pyGame.message);
  refreshLoadButton();
};
document.getElementById("btn-load").onclick = () => {
  if (!pyGame) return;
  const ok = pyGame.load_game();
  if (ok) { hideMenu(); } else { setStatus(pyGame.message); }
};
document.getElementById("btn-help").onclick = () => {
  document.getElementById("help").style.display = "block";
};
document.getElementById("btn-help-close").onclick = () => {
  document.getElementById("help").style.display = "none";
};
document.getElementById("btn-exit").onclick = () => showMenu(false);

// ---------------------------------------------------------------------------
// Аккаунт Яндекса и реклама: игра помнит игрока, на время ролика всё стоит
// ---------------------------------------------------------------------------
// SDK активируем только внутри Яндекс Игр (они открывают игру в iframe).
// Иначе на localhost и в туннеле рекламный таймер каждые 90 секунд звал
// showFullscreenAdv, тот мгновенно ошибался — и игра резко вставала
// на паузу с меню посреди боя.
const IN_YANDEX_GAMES = window.parent !== window;
let ysdk = null;
if (window.YaGames && IN_YANDEX_GAMES) {
  YaGames.init().then((sdk) => {
    ysdk = sdk;
    // Периодическая полноэкранная реклама: на open — пауза мира,
    // на close — меню с кнопками «Продолжить» и «Сохранить»
    setInterval(() => {
      if (inMenu || !pyGame || pyGame.game_over) return;
      ysdk.adv.showFullscreenAdv({
        callbacks: {
          onOpen: () => { paused = true; pyGame.pause_game(); },
          onClose: () => { showMenu(true); },
          // Реклама не показалась — тихо продолжаем игру без меню
          onError: () => {
            paused = false;
            if (pyGame) pyGame.resume_game();
          },
        },
      });
    }, 90000);
    // Аккаунт игрока: у каждого свой слот сохранений, а облако Яндекса
    // возвращает партию даже на другом устройстве
    return sdk.getPlayer({ scopes: false }).catch(() => null);
  }).then((player) => {
    if (!player) return;
    window.islandSaveKey = "island_save_" + player.getUniqueID();
    const nameEl = document.getElementById("player-name");
    nameEl.textContent = "Игрок: " + (player.getName() || "без имени");
    nameEl.style.display = "block";
    // Облачная партия аккаунта -> локальное зеркало (Python читает
    // localStorage синхронно, облако — только через этот мост)
    player.getData(["island_save"]).then((data) => {
      if (data && data.island_save
          && !localStorage.getItem(window.islandSaveKey)) {
        localStorage.setItem(window.islandSaveKey, data.island_save);
      }
      if (pyGame) refreshLoadButton();
    }).catch(() => {});
    // Python зовёт этот мост из _store(): партия уходит в облако аккаунта
    window.islandCloudSave = (text) => {
      player.setData({ island_save: text }, true).catch(() => {});
    };
    if (pyGame) refreshLoadButton();
  }).catch(() => {});
}

// ---------------------------------------------------------------------------
// Ввод: клавиатура и мышь -> строки клавиш для BrowserGame
// ---------------------------------------------------------------------------
// Клавиши читаем по event.code — это ФИЗИЧЕСКАЯ клавиша, поэтому раскладка
// не важна: русская «Ц» на месте W двигает вверх, «Ч» на месте X стреляет.
const CODEMAP = {
  KeyW: "w", KeyA: "a", KeyS: "s", KeyD: "d", KeyF: "f", KeyX: "x",
  KeyE: "e", KeyI: "i", KeyK: "k", KeyQ: "q", KeyR: "r", KeyB: "b",
  KeyC: "c", KeyV: "v", KeyG: "g", KeyT: "t", KeyM: "m", KeyP: "p",
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  Space: "space", Escape: "esc", Enter: "enter", F9: "f9",
};
const KEYMAP = {
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  " ": "space", Escape: "esc", Enter: "enter",
};

function mapKey(event) {
  if (CODEMAP[event.code] !== undefined) return CODEMAP[event.code];
  const digit = /^(Digit|Numpad)([1-9])$/.exec(event.code || "");
  if (digit) return digit[2];
  // Запасной путь для клавиатур, где event.code не приходит
  if (KEYMAP[event.key] !== undefined) return KEYMAP[event.key];
  const key = event.key.toLowerCase();
  if ("wasdfxbcvgtmrqeikp".includes(key) && key.length === 1) return key;
  if (key >= "1" && key <= "9") return key;
  if (key === "f9") return "f9";
  return null;
}

window.addEventListener("keydown", (event) => {
  if (inMenu) {
    if (event.key === "Escape") hideMenu();
    return;
  }
  const key = mapKey(event);
  if (key === null || !pyGame) return;
  event.preventDefault();
  if (!event.repeat) pyGame.press(key);
});

window.addEventListener("keyup", (event) => {
  const key = mapKey(event);
  if (key !== null && pyGame) pyGame.release(key);
});

function toScene(event) {
  const rect = canvas.getBoundingClientRect();
  const scale = rect.width / LOGICAL_W;
  return {
    x: (event.clientX - rect.left) / scale,
    y: (event.clientY - rect.top) / scale,
  };
}

canvas.addEventListener("mousedown", (event) => {
  if (inMenu || !pyGame || !snapshot) return;
  const pos = toScene(event);
  if (event.button === 0) {
    // ЛКМ: слот панели — выбрать, карта — удар в сторону курсора
    const slot = hotbarSlotAt(pos);
    if (slot !== null) { pyGame.select_hotbar_slot(slot + 1); return; }
    attackTowards(pos);
  } else if (event.button === 2) {
    pyGame.use_hotbar_item();
  }
});
canvas.addEventListener("contextmenu", (e) => e.preventDefault());
canvas.addEventListener("wheel", (event) => {
  if (inMenu || !pyGame) return;
  event.preventDefault();
  pyGame.scroll_hotbar(event.deltaY > 0 ? 1 : -1);
}, { passive: false });

// ---------------------------------------------------------------------------
// Сенсорное управление: телефон и планшет играют кнопками на экране
// ---------------------------------------------------------------------------
// Тип устройства определяем сами: телефон, планшет или компьютер —
// и включаем свой режим управления (кнопки на экране или клавиатура
// с мышью). Класс dev-* на body включает нужную раскладку в CSS.
function detectDevice() {
  const ua = navigator.userAgent;
  const coarse = matchMedia("(pointer: coarse)").matches;
  const shortSide = Math.min(screen.width, screen.height);
  // iPad с iPadOS 13+ притворяется Macintosh — узнаём его по тачскрину
  const iPad = /iPad/.test(ua)
    || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  const phone = /Android.*Mobile|iPhone|iPod|Windows Phone/i.test(ua)
    || (coarse && shortSide < 600);
  const tablet = iPad || /Tablet|PlayBook/i.test(ua)
    || (/Android/i.test(ua) && !/Mobile/i.test(ua))
    || (!phone && coarse && shortSide < 1600);
  if (phone) return "phone";
  if (tablet) return "tablet";
  return "desktop";
}

const DEVICE = detectDevice();
document.body.classList.add("dev-" + DEVICE);
const DEVICE_NAMES = {
  phone: "телефон — управление кнопками на экране",
  tablet: "планшет — управление кнопками на экране",
  desktop: "компьютер — клавиатура и мышь",
};
const deviceEl = document.getElementById("device-info");
if (deviceEl) deviceEl.textContent = "Устройство: " + DEVICE_NAMES[DEVICE];

// Вертикальный телефон: показываем просьбу повернуть экран. Ориентацию
// считаем сами по размерам окна — CSS-запрос orientation на части
// телефонов после поворота не пересчитывается, и подсказка не гасла.
function updateOrientation() {
  const portrait = window.innerHeight > window.innerWidth;
  document.body.classList.toggle("portrait", portrait);
}
window.addEventListener("resize", updateOrientation);
window.addEventListener("orientationchange",
                        () => setTimeout(updateOrientation, 100));
updateOrientation();
// Касание по подсказке прячет её насовсем: можно играть и вертикально.
// Гасим все события указателя, чтобы тап не «проскочил» сквозь
// подсказку на кнопки под ней.
const rotateEl = document.getElementById("rotate");
const dismissRotate = (e) => {
  e.preventDefault();
  e.stopPropagation();
  document.body.classList.add("rotate-off");
};
rotateEl.addEventListener("touchstart", dismissRotate, { passive: false });
rotateEl.addEventListener("mousedown", dismissRotate);
rotateEl.addEventListener("click", dismissRotate);

function bindTouchButton(id, key) {
  const el = document.getElementById(id);
  if (!el) return;
  const down = (e) => {
    e.preventDefault();
    if (pyGame && !inMenu) pyGame.press(key);
  };
  const up = (e) => {
    e.preventDefault();
    if (pyGame) pyGame.release(key);
  };
  el.addEventListener("touchstart", down, { passive: false });
  el.addEventListener("touchend", up, { passive: false });
  el.addEventListener("touchcancel", up, { passive: false });
  el.addEventListener("mousedown", down);
  el.addEventListener("mouseup", up);
}

bindTouchButton("t-up", "up");
bindTouchButton("t-down", "down");
bindTouchButton("t-left", "left");
bindTouchButton("t-right", "right");
bindTouchButton("t-attack", "space");
bindTouchButton("t-fire", "x");
bindTouchButton("t-use", "e");
bindTouchButton("t-bag", "i");
bindTouchButton("t-craft", "k");
bindTouchButton("t-map", "m");
bindTouchButton("t-remedy", "r");
bindTouchButton("t-menu", "esc");

function hotbarLayout() {
  const size = 44, step = 48;
  const width = 9 * step - 4;
  return { left: (LOGICAL_W - width) / 2, top: LOGICAL_H - 10 - size,
           size, step };
}

function hotbarSlotAt(pos) {
  const { left, top, size, step } = hotbarLayout();
  for (let i = 0; i < 9; i++) {
    const x = left + i * step;
    if (pos.x >= x && pos.x <= x + size && pos.y >= top && pos.y <= top + size)
      return i;
  }
  return null;
}

function attackTowards(pos) {
  const [ox, oy] = snapshot.origin;
  const px = (snapshot.player.col - ox) * TILE + TILE / 2;
  const py = (snapshot.player.row - oy) * TILE + TILE / 2;
  const dx = pos.x - px, dy = pos.y - py;
  if (dx === 0 && dy === 0) return;
  const key = Math.abs(dx) >= Math.abs(dy)
    ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
  const dirs = { up: [-1, 0], down: [1, 0], left: [0, -1], right: [0, 1] };
  pyGame.facing = dirs[key];
  pyGame.attack(dirs[key][0], dirs[key][1]);
}

// ---------------------------------------------------------------------------
// Игровой цикл
// ---------------------------------------------------------------------------
function loop(time) {
  const dt = Math.min(100, time - lastTime);
  lastTime = time;
  try {
    if (!paused && pyGame) {
      pyGame.tick(dt);
      snapshot = JSON.parse(pyGame.snapshot_json());
    }
    if (snapshot) render(snapshot);
  } catch (err) {
    // Показываем ошибку цикла в меню — так её видно без консоли
    menu.style.display = "flex";
    setStatus("JS: " + err);
    throw err;
  }
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------------------
// Рендер
// ---------------------------------------------------------------------------
function render(s) {
  ctx.fillStyle = "#1e222c";
  ctx.fillRect(0, 0, LOGICAL_W, LOGICAL_H);
  const [ox, oy] = s.origin;

  for (let r = 0; r < s.rows; r++)
    for (let c = 0; c < s.cols; c++)
      drawTile(s.tiles[r][c], c * TILE, r * TILE);

  for (const item of s.items)
    drawItem(item, (item.col - ox) * TILE, (item.row - oy) * TILE);

  // На острове рисуем пиратов и жителей; враги грота — после мрака
  if (!s.in_cave) {
    for (const p of s.pirates)
      drawHumanoid((p.col - ox) * TILE + 20, (p.row - oy) * TILE + 20,
                   "#c6463e", "#3c2a30", "#1c1a22", p.health / 24);
    for (const v of s.villagers)
      drawHumanoid((v.col - ox) * TILE + 20, (v.row - oy) * TILE + 20,
                   "#6080a0", "#46546a", "#2e3a4e", null);
  }

  drawHumanoid((s.player.col - ox) * TILE + 20,
               (s.player.row - oy) * TILE + 20,
               "#f0d65a", "#606e8e", "#5c3c1e", null, s.player.facing);

  for (const b of s.bullets) {
    ctx.fillStyle = "#ffd232";
    ctx.beginPath();
    ctx.arc((b.col - ox) * TILE + 20, (b.row - oy) * TILE + 20, 4, 0, 7);
    ctx.fill();
  }

  if (s.in_cave) {
    drawDarkness(s);
    // Врагов грота рисуем ПОВЕРХ мрака, как в оконной игре: человечек
    // обязан видеть, кто на него идёт (см. draw_spurt_crew в painting.py)
    for (const p of s.pirates) {
      const px = (p.col - ox) * TILE + 20, py = (p.row - oy) * TILE + 20;
      if (p.spurt) drawSpurt(px, py, p.health / 40, false);
      else if (p.minion) drawSpurt(px, py, p.health / 16, true);
    }
    if (s.boss)
      drawBoss(s.boss, (s.boss.col - ox) * TILE + 20,
               (s.boss.row - oy) * TILE + 20);
  }
  drawHeartsHunger(s);
  drawHotbar(s);
  drawMessage(s);

  if (s.inventory_open) drawInventory(s);
  if (s.craft_open) drawCraft(s);
  if (s.map_open && s.map) drawBigMap(s.map);
  if (s.game_over) drawGameOver(s);
}

function drawTile(tile, x, y) {
  ctx.fillStyle = TILE_COLORS[tile] || "#3060a8";
  ctx.fillRect(x, y, TILE, TILE);
  ctx.strokeStyle = "rgba(0,0,0,0.15)";
  ctx.strokeRect(x + 0.5, y + 0.5, TILE - 1, TILE - 1);

  if (tile === "tree") {
    ctx.fillStyle = "#8c5e32";
    ctx.fillRect(x + 17, y + 20, 6, 16);
    ctx.fillStyle = "#2a7a3e";
    circle(x + 20, y + 12, 10); circle(x + 13, y + 18, 7); circle(x + 27, y + 18, 7);
  } else if (tile === "rock") {
    ctx.fillStyle = "#9e9ea6";
    poly([[x+7,y+31],[x+6,y+19],[x+12,y+10],[x+21,y+7],[x+30,y+11],[x+33,y+21],[x+32,y+31]]);
    ctx.fillStyle = "#c6c6ce";
    ctx.fillRect(x + 12, y + 11, 8, 4);
  } else if (tile === "cave" || tile === "cave_wall") {
    ctx.fillStyle = tile === "cave" ? "#3e3a4a" : "#2c2836";
    ctx.fillRect(x + 4, y + 4, TILE - 8, TILE - 8);
  } else if (tile === "cave_exit") {
    ctx.fillStyle = "#7e768c";
    ctx.fillRect(x + 8, y + 5, TILE - 16, TILE - 10);
    ctx.strokeStyle = "#e8e4f2";
    for (let i = 0; i < 3; i++) {
      ctx.beginPath();
      ctx.moveTo(x + 12, y + 13 + i * 8); ctx.lineTo(x + 28, y + 13 + i * 8);
      ctx.stroke();
    }
  } else if (tile === "fire") {
    ctx.fillStyle = "#e68c28"; circle(x + 20, y + 22, 9);
    ctx.fillStyle = "#f5c85a"; circle(x + 20, y + 20, 5);
  } else if (tile === "raft") {
    ctx.fillStyle = "#96653a";
    ctx.fillRect(x + 3, y + 3, TILE - 6, TILE - 6);
    ctx.strokeStyle = "#604018";
    for (let i = 1; i < 3; i++) {
      ctx.beginPath();
      ctx.moveTo(x + 3 + i * 11, y + 3); ctx.lineTo(x + 3 + i * 11, y + 37);
      ctx.stroke();
    }
  } else if (tile === "hut") {
    ctx.fillStyle = "#ac8858"; ctx.fillRect(x + 7, y + 17, 26, 18);
    ctx.fillStyle = "#c4a054";
    poly([[x+3,y+18],[x+37,y+18],[x+20,y+5]]);
    ctx.fillStyle = "#3c2c1e"; ctx.fillRect(x + 16, y + 25, 8, 10);
  } else if (tile === "ore") {
    ctx.fillStyle = "#484c5e";
    poly([[x+7,y+31],[x+6,y+19],[x+12,y+10],[x+21,y+7],[x+30,y+11],[x+33,y+21],[x+32,y+31]]);
    ctx.fillStyle = "#60c8eb";
    poly([[x+16,y+4],[x+12,y+14],[x+20,y+14]]);
    poly([[x+26,y+14],[x+22,y+24],[x+30,y+24]]);
  } else if (tile === "furnace") {
    ctx.fillStyle = "#7a523a"; ctx.fillRect(x + 7, y + 9, 26, 27);
    ctx.fillStyle = "#1e1614";
    ctx.beginPath(); ctx.arc(x + 20, y + 27, 7, Math.PI, 0); ctx.fill();
  }
}

function drawItem(item, x, y) {
  drawItemIcon(item.item, x + 20, y + 20, 34);
}

// Иконки предметов: еда, оружие, материалы, инструменты, снадобья —
// как в оконной игре, только проще (browser/game.js)
function drawItemIcon(name, cx, cy, s) {
  const wood = "#96653a", steel = "#d8dee8";
  ctx.lineCap = "round";
  const L = (x1, y1, x2, y2) => {
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  };

  if (name === "банан") {
    ctx.strokeStyle = "#ffd63c"; ctx.lineWidth = s * 0.16;
    ctx.beginPath(); ctx.arc(cx, cy - 2, s * 0.28, 0.3, Math.PI - 0.6); ctx.stroke();
  } else if (name === "рыба") {
    ctx.fillStyle = "#96cde1";
    ctx.beginPath(); ctx.ellipse(cx, cy, s * 0.3, s * 0.15, 0, 0, 7); ctx.fill();
    poly([[cx - s * 0.28, cy], [cx - s * 0.44, cy - s * 0.15], [cx - s * 0.44, cy + s * 0.15]]);
  } else if (name === "бревно") {
    ctx.fillStyle = wood; ctx.fillRect(cx - s * 0.3, cy - s * 0.14, s * 0.6, s * 0.28);
    ctx.fillStyle = "#c4a06c"; ctx.fillRect(cx + s * 0.18, cy - s * 0.14, s * 0.12, s * 0.28);
  } else if (name === "камень") {
    ctx.fillStyle = "#989aa0";
    poly([[cx - s * 0.26, cy + s * 0.2], [cx - s * 0.14, cy - s * 0.2],
          [cx + s * 0.16, cy - s * 0.24], [cx + s * 0.28, cy + s * 0.1],
          [cx, cy + s * 0.26]]);
  } else if (name === "патрон") {
    ctx.fillStyle = "#d6b25a"; ctx.fillRect(cx - s * 0.09, cy - s * 0.18, s * 0.18, s * 0.36);
    ctx.fillStyle = "#d2965f"; ctx.fillRect(cx - s * 0.09, cy - s * 0.3, s * 0.18, s * 0.14);
  } else if (name === "руда") {
    ctx.fillStyle = "#54586a";
    poly([[cx - s * 0.26, cy + s * 0.2], [cx - s * 0.14, cy - s * 0.2],
          [cx + s * 0.16, cy - s * 0.24], [cx + s * 0.28, cy + s * 0.1],
          [cx, cy + s * 0.26]]);
    ctx.fillStyle = "#60c8eb";
    poly([[cx - s * 0.06, cy - s * 0.26], [cx - s * 0.16, cy], [cx + s * 0.04, cy]]);
  } else if (name === "слиток") {
    ctx.fillStyle = steel;
    poly([[cx - s * 0.28, cy + s * 0.16], [cx - s * 0.2, cy - s * 0.14],
          [cx + s * 0.2, cy - s * 0.14], [cx + s * 0.28, cy + s * 0.16]]);
  } else if (name === "палка") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.14;
    L(cx - s * 0.32, cy + s * 0.32, cx + s * 0.32, cy - s * 0.32);
  } else if (name === "копьё") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.12;
    L(cx - s * 0.32, cy + s * 0.32, cx + s * 0.08, cy - s * 0.08);
    ctx.strokeStyle = steel;
    L(cx + s * 0.08, cy - s * 0.08, cx + s * 0.34, cy - s * 0.34);
  } else if (name === "топор" || name === "железный топор") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.12;
    L(cx - s * 0.32, cy + s * 0.32, cx + s * 0.26, cy - s * 0.26);
    ctx.fillStyle = steel;
    poly([[cx + s * 0.26, cy - s * 0.26], [cx + s * 0.44, cy - s * 0.02],
          [cx + s * 0.08, cy - s * 0.12]]);
  } else if (name === "кирка" || name === "железная кирка") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.12;
    L(cx - s * 0.32, cy + s * 0.32, cx + s * 0.12, cy - s * 0.12);
    ctx.strokeStyle = steel; ctx.lineWidth = s * 0.09;
    L(cx + s * 0.12, cy - s * 0.12, cx + s * 0.4, cy - s * 0.28);
    L(cx + s * 0.12, cy - s * 0.12, cx + s * 0.02, cy - s * 0.42);
  } else if (name === "сабля" || name === "железный меч") {
    ctx.strokeStyle = steel; ctx.lineWidth = s * 0.12;
    L(cx - s * 0.28, cy + s * 0.28, cx + s * 0.34, cy - s * 0.34);
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx - s * 0.28, cy + s * 0.28, cx - s * 0.4, cy + s * 0.4);
  } else if (name === "лук") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    ctx.beginPath(); ctx.arc(cx - s * 0.1, cy, s * 0.4, -1.1, 1.1); ctx.stroke();
    ctx.strokeStyle = "#e8e8ee"; ctx.lineWidth = s * 0.04;
    L(cx - s * 0.1 + s * 0.4 * Math.cos(-1.1), cy + s * 0.4 * Math.sin(-1.1),
      cx - s * 0.1 + s * 0.4 * Math.cos(1.1), cy + s * 0.4 * Math.sin(1.1));
  } else if (name === "стрела") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.08;
    L(cx - s * 0.28, cy + s * 0.28, cx + s * 0.24, cy - s * 0.24);
    ctx.fillStyle = steel;
    poly([[cx + s * 0.24, cy - s * 0.24], [cx + s * 0.1, cy - s * 0.28],
          [cx + s * 0.18, cy - s * 0.1]]);
    ctx.strokeStyle = "#c83c3c"; ctx.lineWidth = s * 0.06;
    L(cx - s * 0.28, cy + s * 0.28, cx - s * 0.16, cy + s * 0.2);
  } else if (name === "ракетница" || name === "автомат" ||
             name === "сигнальная ракетница") {
    ctx.strokeStyle = steel; ctx.lineWidth = s * 0.14;
    L(cx - s * 0.32, cy + s * 0.24, cx + s * 0.28, cy - s * 0.24);
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.12;
    L(cx - s * 0.32, cy + s * 0.24, cx - s * 0.14, cy + s * 0.04);
    if (name === "автомат") {
      ctx.fillStyle = steel; ctx.fillRect(cx - s * 0.04, cy, s * 0.12, s * 0.24);
    }
    ctx.fillStyle = "#f0842d"; circle(cx + s * 0.34, cy - s * 0.28, s * 0.1);
  } else if (name === "доски") {
    ctx.fillStyle = wood;
    for (let i = -1; i <= 1; i++)
      ctx.fillRect(cx - s * 0.34, cy + i * s * 0.18 - s * 0.06, s * 0.68, s * 0.12);
  } else if (name === "верёвка") {
    ctx.strokeStyle = "#c4a460"; ctx.lineWidth = s * 0.12;
    ctx.beginPath(); ctx.arc(cx, cy, s * 0.26, 0, 7); ctx.stroke();
  } else if (name === "уголь") {
    ctx.fillStyle = "#2e2e34";
    poly([[cx - s * 0.28, cy + s * 0.2], [cx - s * 0.14, cy - s * 0.24],
          [cx + s * 0.24, cy - s * 0.14], [cx + s * 0.28, cy + s * 0.24]]);
  } else if (name === "факел" || name === "сигнальный факел") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx, cy + s * 0.38, cx, cy - s * 0.04);
    ctx.fillStyle = "#f0842d"; circle(cx, cy - s * 0.2, s * (name === "сигнальный факел" ? 0.2 : 0.15));
    ctx.fillStyle = "#f5c85a"; circle(cx, cy - s * 0.18, s * 0.08);
  } else if (name === "карта") {
    ctx.fillStyle = "#eedeaa"; ctx.fillRect(cx - s * 0.34, cy - s * 0.26, s * 0.68, s * 0.52);
    ctx.strokeStyle = "#8c6e3c"; ctx.lineWidth = 1.5;
    ctx.strokeRect(cx - s * 0.34, cy - s * 0.26, s * 0.68, s * 0.52);
    ctx.strokeStyle = "#c83c3c"; ctx.lineWidth = s * 0.07;
    L(cx + s * 0.1, cy - s * 0.1, cx + s * 0.24, cy + s * 0.04);
    L(cx + s * 0.24, cy - s * 0.1, cx + s * 0.1, cy + s * 0.04);
  } else if (name === "печь") {
    ctx.fillStyle = "#7a523a"; ctx.fillRect(cx - s * 0.3, cy - s * 0.24, s * 0.6, s * 0.52);
    ctx.fillStyle = "#1e1614";
    ctx.beginPath(); ctx.arc(cx, cy + s * 0.12, s * 0.13, Math.PI, 0); ctx.fill();
  } else if (name === "бинт") {
    ctx.fillStyle = "#eeeeea"; ctx.fillRect(cx - s * 0.3, cy - s * 0.18, s * 0.6, s * 0.36);
    ctx.strokeStyle = "#be3c3c"; ctx.lineWidth = s * 0.08;
    L(cx - s * 0.11, cy, cx + s * 0.11, cy);
    L(cx, cy - s * 0.11, cx, cy + s * 0.11);
  } else if (name === "лечебный отвар") {
    ctx.fillStyle = "#78503c"; ctx.fillRect(cx - s * 0.14, cy - s * 0.04, s * 0.28, s * 0.34);
    ctx.strokeStyle = "#78503c"; ctx.lineWidth = s * 0.08;
    L(cx, cy - s * 0.28, cx, cy - s * 0.04);
  } else if (name === "аптечка") {
    ctx.fillStyle = "#e8d878"; ctx.fillRect(cx - s * 0.3, cy - s * 0.18, s * 0.6, s * 0.42);
    ctx.strokeStyle = "#be3c3c"; ctx.lineWidth = s * 0.08;
    L(cx - s * 0.11, cy + s * 0.03, cx + s * 0.11, cy + s * 0.03);
    L(cx, cy - s * 0.09, cx, cy + s * 0.15);
  } else if (name === "кольчуга") {
    ctx.fillStyle = "#98a0ae";
    poly([[cx - s * 0.28, cy - s * 0.28], [cx + s * 0.28, cy - s * 0.28],
          [cx + s * 0.36, cy], [cx + s * 0.18, cy + s * 0.32],
          [cx - s * 0.18, cy + s * 0.32], [cx - s * 0.36, cy]]);
  } else if (name === "шлем") {
    ctx.fillStyle = steel;
    ctx.beginPath(); ctx.arc(cx, cy + s * 0.04, s * 0.28, Math.PI, 0); ctx.fill();
    ctx.fillRect(cx - s * 0.05, cy + s * 0.04, s * 0.1, s * 0.28);
  } else if (name === "удочка") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.08;
    L(cx - s * 0.28, cy + s * 0.28, cx + s * 0.28, cy - s * 0.28);
    ctx.strokeStyle = "#dce6f0"; ctx.lineWidth = s * 0.04;
    L(cx + s * 0.28, cy - s * 0.28, cx + s * 0.14, cy + s * 0.28);
  } else if (name === "весло") {
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.09;
    L(cx - s * 0.28, cy - s * 0.28, cx + s * 0.18, cy + s * 0.18);
    ctx.fillStyle = "#aa7c48";
    poly([[cx + s * 0.08, cy + s * 0.08], [cx + s * 0.34, cy + s * 0.22],
          [cx + s * 0.34, cy + s * 0.4], [cx + s * 0.1, cy + s * 0.3]]);
  } else if (name === "сеть") {
    ctx.strokeStyle = "#c4a460"; ctx.lineWidth = s * 0.05;
    for (let i = -1; i <= 1; i++) {
      L(cx + i * s * 0.18, cy - s * 0.28, cx + i * s * 0.18, cy + s * 0.28);
      L(cx - s * 0.28, cy + i * s * 0.18, cx + s * 0.28, cy + i * s * 0.18);
    }
  } else if (name === "дубина" || name === "палица" || name === "шипастая палица") {
    // Деревянная дубина: утолщение наверху, у шипастой — гвозди
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx - s * 0.3, cy + s * 0.34, cx + s * 0.14, cy - s * 0.1);
    ctx.fillStyle = "#7a4e28"; circle(cx + s * 0.2, cy - s * 0.16, s * 0.16);
    if (name === "шипастая палица") {
      ctx.strokeStyle = steel; ctx.lineWidth = s * 0.05;
      L(cx + s * 0.2, cy - s * 0.32, cx + s * 0.2, cy - s * 0.4);
      L(cx + s * 0.04, cy - s * 0.16, cx - s * 0.04, cy - s * 0.16);
      L(cx + s * 0.36, cy - s * 0.16, cx + s * 0.44, cy - s * 0.16);
    }
  } else if (name === "булава" || name === "кистень") {
    // Булава: рукоять и железный шар; кистень — шар на цепочке
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.09;
    L(cx - s * 0.32, cy + s * 0.32, cx + s * 0.06, cy - s * 0.06);
    ctx.fillStyle = "#8a8f9a";
    if (name === "кистень") {
      ctx.strokeStyle = steel; ctx.lineWidth = s * 0.04;
      L(cx + s * 0.06, cy - s * 0.06, cx + s * 0.22, cy - s * 0.22);
      circle(cx + s * 0.28, cy - s * 0.28, s * 0.12);
    } else {
      circle(cx + s * 0.14, cy - s * 0.14, s * 0.16);
    }
  } else if (name === "каменный молот" || name === "двуручный молот") {
    // Молот: рукоять и прямоугольный боёк (у двуручного длиннее и больше)
    const long = name === "двуручный молот";
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.09;
    L(cx - s * (long ? 0.38 : 0.3), cy + s * (long ? 0.38 : 0.3),
      cx + s * 0.14, cy - s * 0.14);
    ctx.fillStyle = long ? steel : "#989aa0";
    ctx.save(); ctx.translate(cx + s * 0.18, cy - s * 0.18);
    ctx.rotate(-Math.PI / 4);
    ctx.fillRect(-s * 0.16, -s * (long ? 0.16 : 0.12),
                 s * 0.32, s * (long ? 0.32 : 0.24));
    ctx.restore();
  } else if (name === "каменный нож" || name === "кинжал") {
    // Нож: короткое лезвие и рукоять (кинжал — со стальным лезвием)
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx - s * 0.3, cy + s * 0.3, cx - s * 0.1, cy + s * 0.1);
    ctx.strokeStyle = name === "кинжал" ? steel : "#989aa0";
    ctx.lineWidth = s * 0.11;
    L(cx - s * 0.1, cy + s * 0.1, cx + s * 0.3, cy - s * 0.3);
  } else if (name === "секач" || name === "тесак") {
    // Тесак: рукоять и широкое прямое лезвие
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx - s * 0.32, cy + s * 0.32, cx - s * 0.08, cy + s * 0.08);
    ctx.fillStyle = steel;
    poly([[cx - s * 0.08, cy + s * 0.08], [cx + s * 0.28, cy - s * 0.28],
          [cx + s * 0.4, cy - s * 0.08], [cx + s * 0.04, cy + s * 0.2]]);
  } else if (name === "чекан" || name === "клевец") {
    // Чекан: рукоять и остриё-клюв наверху
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.09;
    L(cx - s * 0.3, cy + s * 0.32, cx + s * 0.1, cy - s * 0.12);
    ctx.strokeStyle = steel; ctx.lineWidth = s * 0.08;
    L(cx + s * 0.1, cy - s * 0.12, cx + s * 0.36, cy - s * 0.04);
    L(cx + s * 0.1, cy - s * 0.12, cx + s * 0.06, cy - s * 0.36);
  } else if (name === "секира") {
    // Секира: топор с лезвием с двух сторон
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.1;
    L(cx - s * 0.3, cy + s * 0.32, cx + s * 0.18, cy - s * 0.18);
    ctx.fillStyle = steel;
    poly([[cx + s * 0.18, cy - s * 0.18], [cx + s * 0.42, cy - s * 0.06],
          [cx + s * 0.08, cy - s * 0.06]]);
    poly([[cx + s * 0.18, cy - s * 0.18], [cx + s * 0.06, cy - s * 0.42],
          [cx + s * 0.06, cy - s * 0.06]]);
  } else if (name === "алебарда" || name === "бердыш" || name === "глефа" ||
             name === "рогатина" || name === "гарпун" || name === "острога") {
    // Древковое: длинное древко, навершие у каждого своё
    ctx.strokeStyle = wood; ctx.lineWidth = s * 0.08;
    L(cx - s * 0.36, cy + s * 0.36, cx + s * 0.2, cy - s * 0.2);
    const tx = cx + s * 0.2, ty = cy - s * 0.2;
    ctx.strokeStyle = steel; ctx.fillStyle = steel;
    if (name === "рогатина" || name === "острога") {
      // Вилы: два или три зубца
      ctx.lineWidth = s * 0.06;
      L(tx, ty, tx + s * 0.2, ty - s * 0.2);
      L(tx, ty, tx + s * 0.06, ty - s * 0.26);
      if (name === "острога") L(tx, ty, tx + s * 0.26, ty - s * 0.06);
    } else if (name === "гарпун") {
      // Копьё с зазубриной
      ctx.lineWidth = s * 0.07;
      L(tx, ty, tx + s * 0.22, ty - s * 0.22);
      L(tx + s * 0.1, ty - s * 0.1, tx + s * 0.04, ty - s * 0.18);
    } else if (name === "глефа") {
      // Длинный меч на древке
      ctx.lineWidth = s * 0.09;
      L(tx, ty, tx + s * 0.28, ty - s * 0.28);
    } else {
      // Алебарда и бердыш: лезвие-полумесяц у острия
      poly([[tx, ty], [tx + s * 0.26, ty - s * 0.1],
            [tx + s * 0.14, ty + s * 0.14]]);
      ctx.lineWidth = s * 0.06;
      L(tx, ty, tx + s * 0.2, ty - s * 0.2);
    }
  } else if (name === "жареная рыба" || name === "пир рыбака") {
    // Рыба на тарелке; у пира — вторая рыбка
    ctx.fillStyle = "#e8ecf4"; circle(cx, cy + s * 0.06, s * 0.3);
    ctx.fillStyle = "#c88a4a";
    ctx.beginPath(); ctx.ellipse(cx, cy, s * 0.24, s * 0.12, 0, 0, 7); ctx.fill();
    poly([[cx - s * 0.22, cy], [cx - s * 0.36, cy - s * 0.12],
          [cx - s * 0.36, cy + s * 0.12]]);
    if (name === "пир рыбака") {
      ctx.fillStyle = "#daa25c";
      ctx.beginPath(); ctx.ellipse(cx + s * 0.05, cy - s * 0.14, s * 0.18,
                                   s * 0.09, 0, 0, 7); ctx.fill();
    }
  } else if (name === "печёный банан") {
    ctx.strokeStyle = "#d8a03c"; ctx.lineWidth = s * 0.16;
    ctx.beginPath(); ctx.arc(cx, cy - 2, s * 0.28, 0.3, Math.PI - 0.6); ctx.stroke();
    ctx.fillStyle = "#8a5a24"; circle(cx + s * 0.22, cy + s * 0.12, s * 0.05);
  } else {
    // Блюда и всё остальное: тарелка с содержимым
    ctx.fillStyle = "#e8ecf4"; circle(cx, cy, s * 0.3);
    ctx.fillStyle = "#eebe54"; circle(cx, cy, s * 0.17);
  }
}

function drawHumanoid(cx, cy, shirt, pants, hair, hpRatio, facing) {
  ctx.lineCap = "round";
  // ноги
  ctx.strokeStyle = pants; ctx.lineWidth = 4;
  line(cx - 3, cy + 5, cx - 4, cy + 12); line(cx + 3, cy + 5, cx + 4, cy + 12);
  // руки
  ctx.strokeStyle = shirt;
  line(cx - 4, cy - 1, cx - 8, cy + 6); line(cx + 4, cy - 1, cx + 8, cy + 6);
  // туловище
  ctx.fillStyle = shirt;
  roundRect(cx - 6, cy - 4, 12, 11, 4);
  ctx.strokeStyle = "#281e14"; ctx.lineWidth = 1.5;
  ctx.strokeRect(cx - 6, cy - 4, 12, 11);
  // голова и волосы
  ctx.fillStyle = "#eebe98"; circle(cx, cy - 10, 6);
  ctx.strokeStyle = hair; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(cx, cy - 10, 6, Math.PI, 0); ctx.stroke();
  // глаза
  const [dr, dc] = facing || [0, 0];
  ctx.fillStyle = "#281e14";
  circle(cx - 2 + dc * 2, cy - 10 + dr, 1.2);
  circle(cx + 2 + dc * 2, cy - 10 + dr, 1.2);
  // полоска здоровья
  if (hpRatio !== null && hpRatio !== undefined && hpRatio < 1) {
    ctx.fillStyle = "#2c303c"; ctx.fillRect(cx - 12, cy - 22, 24, 4);
    ctx.fillStyle = "#e86060";
    ctx.fillRect(cx - 11, cy - 21, 22 * Math.max(0, hpRatio), 2);
  }
}

// Спут и его слуги: огненные человечки с огоньком на макушке,
// у главаря — клешня (см. draw_spurt в painting.py)
function drawSpurt(cx, cy, hpRatio, small) {
  const body = small ? "#faa57d" : "#e86e4e";
  const dark = "#782820";
  drawHumanoid(cx, cy, body, dark, dark, hpRatio);
  ctx.fillStyle = "#ffc850"; circle(cx, cy - 16, small ? 3 : 4);
  ctx.fillStyle = "#ff783c"; circle(cx, cy - 14, small ? 1.6 : 2.4);
  if (!small) {
    ctx.strokeStyle = dark; ctx.lineWidth = 3; ctx.lineCap = "round";
    line(cx + 8, cy + 3, cx + 16, cy - 2);
    line(cx + 16, cy - 2, cx + 19, cy + 3);
  }
}

function drawBoss(boss, cx, cy) {  const guard = boss.kind === "guard";
  const body = guard ? "#965aaa" : "#7abe5c";
  const dark = guard ? "#46285a" : "#2c4a22";
  drawHumanoid(cx, cy, body, dark, dark, boss.health / boss.max);
  // хлыст
  ctx.strokeStyle = "#96653a"; ctx.lineWidth = 3; ctx.lineCap = "round";
  line(cx - 8, cy + 6, cx - 16, cy + 12);
}

function drawDarkness(s) {
  const [ox, oy] = s.origin;
  const px = (s.player.col - ox) * TILE + 20;
  const py = (s.player.row - oy) * TILE + 20;
  const radius = s.light_radius * TILE;
  const g = ctx.createRadialGradient(px, py, radius * 0.4, px, py, radius * 1.8);
  g.addColorStop(0, "rgba(4,4,10,0)");
  g.addColorStop(1, `rgba(4,4,10,${s.darkness / 255})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, LOGICAL_W, LOGICAL_H);
}

function drawHeartsHunger(s) {
  const { left, top } = hotbarLayout();
  const y = top - 47;
  for (let i = 0; i < 10; i++) {
    const ratio = Math.min(Math.max(s.health - i * 10, 0), 10) / 10;
    drawHeart(left + 2 + i * 18, y, ratio);
  }
  const hw = 10 * 18 - 2;
  for (let i = 0; i < 10; i++) {
    const ratio = Math.min(Math.max(s.hunger - i * 10, 0), 10) / 10;
    drawDrumstick(left + (9 * 48 - 4) - 2 - hw + i * 18, y, ratio);
  }
}

function drawHeart(x, y, ratio) {
  heartPath(x, y, 16);
  ctx.fillStyle = "#421a1a"; ctx.fill();
  if (ratio > 0) {
    ctx.save();
    ctx.beginPath(); ctx.rect(x - 1, y - 1, 16 * ratio + 1, 18); ctx.clip();
    heartPath(x, y, 16);
    ctx.fillStyle = "#d43030"; ctx.fill();
    ctx.restore();
  }
}

function heartPath(x, y, s) {
  ctx.beginPath();
  ctx.moveTo(x + s * 0.5, y + s * 0.92);
  ctx.lineTo(x + s * 0.06, y + s * 0.45);
  ctx.bezierCurveTo(x - s * 0.02, y + s * 0.12, x + s * 0.34, y - s * 0.04, x + s * 0.5, y + s * 0.22);
  ctx.bezierCurveTo(x + s * 0.66, y - s * 0.04, x + s * 1.02, y + s * 0.12, x + s * 0.94, y + s * 0.45);
  ctx.closePath();
}

function drawDrumstick(x, y, ratio) {
  drumPath(x, y, 16, "#56341e");
  if (ratio > 0) {
    ctx.save();
    ctx.beginPath(); ctx.rect(x - 1, y - 1, 16 * ratio + 1, 18); ctx.clip();
    drumPath(x, y, 16, "#c67638");
    ctx.restore();
  }
}

function drumPath(x, y, s, color) {
  ctx.fillStyle = color;
  ctx.beginPath(); ctx.ellipse(x + s * 0.36, y + s * 0.42, s * 0.3, s * 0.32, 0, 0, 7);
  ctx.fill();
  ctx.strokeStyle = "#eee8dc"; ctx.lineWidth = 2.5; ctx.lineCap = "round";
  line(x + s * 0.55, y + s * 0.55, x + s * 0.82, y + s * 0.82);
  ctx.fillStyle = "#eee8dc";
  circle(x + s * 0.84, y + s * 0.78, 2.4); circle(x + s * 0.78, y + s * 0.86, 2.4);
}

function drawHotbar(s) {
  const { left, top, size, step } = hotbarLayout();
  const width = 9 * step - 4;
  ctx.fillStyle = "rgba(22,26,36,0.85)";
  ctx.strokeStyle = "#303848";
  roundRect(left - 6, top - 6, width + 12, size + 12, 4);
  ctx.strokeRect(left - 6, top - 6, width + 12, size + 12);

  for (let i = 0; i < 9; i++) {
    const x = left + i * step;
    ctx.fillStyle = i < s.hotbar.length ? "rgba(38,44,58,0.9)"
                                        : "rgba(64,74,92,0.85)";
    ctx.fillRect(x, top, size, size);
    ctx.strokeStyle = "#303848"; ctx.lineWidth = 1;
    ctx.strokeRect(x, top, size, size);
    ctx.fillStyle = "#96a0b2"; ctx.font = "8px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(String(i + 1), x + size - 3, top + 9);
    if (i < s.hotbar.length) {
      const entry = s.hotbar[i];
      drawItem({ item: entry.item },
               x + size / 2 - 20, top + size / 2 - 20);
      ctx.fillStyle = "#f8f9fc"; ctx.font = "bold 10px sans-serif";
      ctx.textAlign = "right";
      if (entry.count > 1) ctx.fillText(String(entry.count), x + size - 3, top + size - 4);
      if (i === s.selected) {
        ctx.strokeStyle = "#f8f9fc"; ctx.lineWidth = 3;
        ctx.strokeRect(x - 2, top - 2, size + 4, size + 4);
      }
    }
  }

  ctx.fillStyle = "#f8f9fc"; ctx.font = "bold 11px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(s.hotbar_title, left + width / 2, top - 8);
}

function drawMessage(s) {
  if (!s.message) return;
  ctx.fillStyle = "rgba(10,14,22,0.6)";
  ctx.fillRect(6, 6, LOGICAL_W - 12, 22);
  ctx.fillStyle = "#ffe278"; ctx.font = "bold 12px sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(s.message, 12, 21);
}

function panel(title, lines, footer) {
  const lineH = 26;
  const w = 640, h = Math.min(520, 96 + lines.length * lineH);
  const x = (LOGICAL_W - w) / 2, y = (LOGICAL_H - h) / 2;
  ctx.fillStyle = "rgba(18,22,30,0.95)";
  ctx.strokeStyle = "#5c667a"; ctx.lineWidth = 2;
  roundRect(x, y, w, h, 8);
  ctx.strokeRect(x, y, w, h);
  ctx.fillStyle = "#78c8ff"; ctx.font = "bold 16px sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(title, x + 20, y + 28);

  // Список может быть длиннее окна (в мастерской 45+ рецептов):
  // показываем окно вокруг выбранной строки, иначе выбор «уезжает»
  // за край и кажется, что список не листается.
  const maxVisible = Math.floor((h - 96) / lineH);
  const selected = Math.max(0, lines.findIndex((l) => l.bold));
  let start = 0;
  if (lines.length > maxVisible) {
    start = Math.min(selected - (maxVisible >> 1), lines.length - maxVisible);
    start = Math.max(0, start);
  }
  const visible = lines.slice(start, start + maxVisible);

  let ty = y + 60;
  for (const line of visible) {
    let tx = x + 20;
    if (line.icon) {
      drawItemIcon(line.icon, tx + 10, ty - 4, 20);
      tx += 28;
    }
    ctx.fillStyle = line.color || "#e1e6f0";
    ctx.font = (line.bold ? "bold " : "") + "12px sans-serif";
    ctx.fillText(line.text, tx, ty);
    ty += lineH;
  }
  ctx.fillStyle = "#96a0b2"; ctx.font = "11px sans-serif";
  ctx.textAlign = "right";
  if (start > 0) ctx.fillText("▲ ещё " + start, x + w - 20, y + 28);
  const below = lines.length - start - visible.length;
  if (below > 0) ctx.fillText("▼ ещё " + below, x + w - 20, y + h - 12);
  ctx.textAlign = "left";
  if (footer) {
    ctx.fillStyle = "#96a0b2"; ctx.font = "11px sans-serif";
    ctx.fillText(footer, x + 20, y + h - 14);
  }
}

function drawInventory(s) {
  const lines = s.inventory_list.map((l) => ({
    text: `${l.num}. ${l.text} — ${l.hint}`,
    color: l.selected ? "#ffe278" : "#e1e6f0",
    bold: l.selected,
    icon: l.item,
  }));
  panel("Сумка (E — использовать, ← → — выбрать, Esc — закрыть)",
        lines.length ? lines : [{ text: "пусто", color: "#96a0b2" }]);
}

function drawCraft(s) {
  const lines = s.craft_list.map((l) => ({
    text: `${l.num}. [${l.group}] ${l.text}`,
    color: l.selected ? "#ffe278" : (l.available ? "#96dc96" : "#967878"),
    bold: l.selected,
    icon: l.item,
  }));
  panel("Мастерская (E — смастерить, ↑ ↓ — выбрать, Esc — закрыть)", lines);
}

function drawBigMap(m) {
  const cell = 7;
  const w = m.cols * cell, h = m.rows * cell;
  const x = (LOGICAL_W - w) / 2, y = (LOGICAL_H - h) / 2;
  ctx.fillStyle = "rgba(14,18,26,0.9)";
  ctx.fillRect(x - 10, y - 28, w + 20, h + 50);
  ctx.fillStyle = "#78c8ff"; ctx.font = "bold 13px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(m.in_cave ? "Карта грота" : "Карта архипелага",
               x + w / 2, y - 10);

  const [ox, oy] = m.origin;
  for (let r = 0; r < m.rows; r++)
    for (let c = 0; c < m.cols; c++) {
      const t = m.tiles[r][c];
      if (!t) continue;
      ctx.fillStyle = TILE_COLORS[t] || "#3060a8";
      if (t === "water" || t === "raft") ctx.fillStyle = "#284a88";
      ctx.fillRect(x + c * cell, y + r * cell, cell, cell);
    }

  const mark = (row, col, color, rad) => {
    ctx.fillStyle = color;
    circle(x + (col - ox) * cell + 3, y + (row - oy) * cell + 3, rad);
  };
  for (const [r, c] of m.pirates) mark(r, c, "#c6463e", 2.5);
  if (m.raft) mark(m.raft[0], m.raft[1], "#96653a", 3);
  for (const [r, c] of m.caves) mark(r, c, "#1e1a28", 2.5);
  for (const [r, c] of m.guard) {
    ctx.fillStyle = "#f0eef4";
    circle(x + (c - ox) * cell + 3, y + (r - oy) * cell + 3, 3);
    ctx.fillStyle = "#1e1a22";
    circle(x + (c - ox) * cell + 2, y + (r - oy) * cell + 2, 1);
    circle(x + (c - ox) * cell + 4, y + (r - oy) * cell + 2, 1);
  }
  mark(m.player[0], m.player[1], "#f0d65a", 4);

  ctx.fillStyle = "#96a0b2"; ctx.font = "10px sans-serif";
  ctx.fillText("● вы  ● пираты  ● пещеры  ☠ Страж  ● плот   M — убрать",
               x + w / 2, y + h + 16);
}

function drawGameOver(s) {
  ctx.fillStyle = "rgba(10,12,18,0.8)";
  ctx.fillRect(0, 0, LOGICAL_W, LOGICAL_H);
  ctx.fillStyle = "#ffe278"; ctx.textAlign = "center";
  ctx.font = "bold 24px sans-serif";
  const title = s.won ? (s.win_title || "Человечек спасся!")
                      : (s.defeat_title || "Пираты одолели человечка!");
  ctx.fillText(title, LOGICAL_W / 2, 220);
  ctx.font = "15px sans-serif";
  ctx.fillText(`Повержено пиратов: ${s.defeated}   Шагов: ${s.steps}`,
               LOGICAL_W / 2, 270);
  ctx.fillText("Esc — меню: там «Играть» начинает заново",
               LOGICAL_W / 2, 310);
}

// ---------------------------------------------------------------------------
// Мелкие помощники рисования
// ---------------------------------------------------------------------------
function circle(x, y, r) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
}
function line(x1, y1, x2, y2) {
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
}
function poly(points) {
  ctx.beginPath();
  ctx.moveTo(points[0][0], points[0][1]);
  for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]);
  ctx.closePath(); ctx.fill();
}
function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.fill();
}

// Растягиваем канвас на окно с сохранением пропорций
function fitCanvas() {
  const scale = Math.min(window.innerWidth / LOGICAL_W,
                         window.innerHeight / LOGICAL_H);
  canvas.style.width = `${LOGICAL_W * scale}px`;
  canvas.style.height = `${LOGICAL_H * scale}px`;
}
window.addEventListener("resize", fitCanvas);
fitCanvas();

boot().catch((err) => {
  setStatus("Не удалось загрузить игру: " + err);
  console.error(err);
});
