const express = require('express');
const path = require('path');
const fs = require('fs');
const { createCanvas, loadImage, GlobalFonts } = require('@napi-rs/canvas');

const app = express();
const port = process.env.EPG_PORT || 3001;

app.get('/health', (req, res) => {
    res.json({ status: 'ok' });
});

// Register emoji font
const emojiFontPath = path.join(__dirname, 'fonts', 'NotoColorEmoji.ttf');
if (fs.existsSync(emojiFontPath)) {
    GlobalFonts.registerFromPath(emojiFontPath, 'NotoColorEmoji');
    console.log('Emoji font loaded');
}

// Палитра Catppuccin Mocha
const catppuccin = {
    base: '#1e1e2e',
    surface0: '#313244',
    surface1: '#45475a',
    text: '#cdd6f3',
    subtext0: '#a6adc8',
    red: '#f38ba8',
    peach: '#fab387',
    yellow: '#f9e2af',
    green: '#a6e3a1',
    blue: '#89b4fa',
    lavender: '#b4befe',
    overlay: 'rgba(30, 30, 46, 0.7)' // Полупрозрачный слой
};

const monthNames = [
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
];

const monthNamesShort = [
    'Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн',
    'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек'
];

// --- Утилиты ---

function hexToRgb(hex) {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? {
        r: parseInt(result[1], 16),
        g: parseInt(result[2], 16),
        b: parseInt(result[3], 16)
    } : { r: 0, g: 0, b: 0 };
}

function lerpColor(color1, color2, t) {
    const c1 = hexToRgb(color1);
    const c2 = hexToRgb(color2);
    const r = Math.round(c1.r + (c2.r - c1.r) * t);
    const g = Math.round(c1.g + (c2.g - c1.g) * t);
    const b = Math.round(c1.b + (c2.b - c1.b) * t);
    return `rgb(${r}, ${g}, ${b})`;
}

function getColorByPercent(percent) {
    if (percent === null || percent === undefined) return catppuccin.surface0;
    if (percent <= 33) return lerpColor(catppuccin.red, catppuccin.peach, percent / 33);
    else if (percent <= 66) return lerpColor(catppuccin.peach, catppuccin.yellow, (percent - 33) / 33);
    else return lerpColor(catppuccin.yellow, catppuccin.green, (percent - 66) / 34);
}

// --- Рисование ---

async function drawMonth(data, backgroundPath) {
    const { year, month, days, routine = {} } = data;
    
    // 1. Инициализация холста
    const width = 800;
    const height = 800;
    const canvas = createCanvas(width, height);
    const ctx = canvas.getContext('2d');

    // 2. Фон
    if (backgroundPath && fs.existsSync(backgroundPath)) {
        try {
            const bgImage = await loadImage(backgroundPath);
            // "cover" эффект
            const ratio = Math.max(width / bgImage.width, height / bgImage.height);
            const centerShift_x = (width - bgImage.width * ratio) / 2;
            const centerShift_y = (height - bgImage.height * ratio) / 2;
            ctx.drawImage(bgImage, 0, 0, bgImage.width, bgImage.height, centerShift_x, centerShift_y, bgImage.width * ratio, bgImage.height * ratio);
            
            // Затемнение
            ctx.fillStyle = catppuccin.overlay;
            ctx.fillRect(0, 0, width, height);
        } catch (e) {
            ctx.fillStyle = catppuccin.base;
            ctx.fillRect(0, 0, width, height);
        }
    } else {
        ctx.fillStyle = catppuccin.base;
        ctx.fillRect(0, 0, width, height);
    }

    // 3. Расчет сетки
    const padding = 50;
    const headerHeight = 80;
    const gap = 12;
    const cols = 7;
    const rows = 6;
    const gridWidth = width - (padding * 2);
    const cellSize = (gridWidth - (gap * (cols - 1))) / cols;
    const startY = padding + headerHeight + 50; // 50 под дни недели

    // 4. Заголовок
    ctx.fillStyle = catppuccin.text;
    ctx.font = 'bold 48px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(`${monthNames[month]} ${year}`, width / 2, padding + 50);

    // 5. Дни недели
    const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    ctx.font = '600 24px sans-serif';
    ctx.fillStyle = catppuccin.subtext0;
    weekDays.forEach((day, i) => {
        const x = padding + i * (cellSize + gap) + cellSize / 2;
        ctx.fillText(day, x, padding + headerHeight + 20);
    });

    // 6. Отрисовка дней
    const firstDay = new Date(year, month, 1).getDay();
    const startOffset = firstDay === 0 ? 6 : firstDay - 1;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const today = new Date();
    const isCurrentMonth = today.getFullYear() === year && today.getMonth() === month;

    let currentRow = 0;
    let currentCol = startOffset;

    for (let day = 1; day <= daysInMonth; day++) {
        const x = padding + currentCol * (cellSize + gap);
        const y = startY + currentRow * (cellSize + gap);
        
        const percent = days[day];
        const isFuture = isCurrentMonth && day > today.getDate();
        const isToday = isCurrentMonth && day === today.getDate();
        const hasRoutine = routine[day] && routine[day].total > 0;
        
        // Цвет ячейки
        let color = getColorByPercent(percent);
        if (isFuture) color = catppuccin.surface0;
        else if (percent === null || percent === undefined) color = catppuccin.surface0;

        // Рисуем квадрат с закруглением
        ctx.fillStyle = color;
        if (isFuture || (percent === null && !isToday)) ctx.globalAlpha = 0.5;
        
        // roundRect поддерживается в @napi-rs/canvas
        ctx.beginPath();
        ctx.roundRect(x, y, cellSize, cellSize, 12);
        ctx.fill();
        ctx.globalAlpha = 1.0;

        // Обводка для сегодня
        if (isToday) {
            ctx.strokeStyle = catppuccin.blue;
            ctx.lineWidth = 4;
            ctx.stroke(); // stroke уже идет по пути roundRect
        }

        // Индикатор рутины (внутренняя рамка)
        if (hasRoutine) {
            ctx.beginPath();
            ctx.roundRect(x + 5, y + 5, cellSize - 10, cellSize - 10, 8);
            ctx.strokeStyle = catppuccin.lavender;
            ctx.lineWidth = 2;
            ctx.stroke();
        }

        currentCol++;
        if (currentCol >= 7) {
            currentCol = 0;
            currentRow++;
        }
    }

    // 7. Легенда (градиент)
    const legendWidth = 250;
    const legendHeight = 20;
    const legendX = (width - legendWidth) / 2;
    const legendY = height - padding - 30;

    const gradient = ctx.createLinearGradient(legendX, 0, legendX + legendWidth, 0);
    gradient.addColorStop(0, catppuccin.red);
    gradient.addColorStop(0.33, catppuccin.peach);
    gradient.addColorStop(0.66, catppuccin.yellow);
    gradient.addColorStop(1, catppuccin.green);

    ctx.fillStyle = gradient;
    ctx.beginPath();
    ctx.roundRect(legendX, legendY, legendWidth, legendHeight, 6);
    ctx.fill();

    // Текст легенды
    ctx.fillStyle = catppuccin.subtext0;
    ctx.font = '500 16px sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText('0%', legendX - 10, legendY + 16);
    ctx.textAlign = 'left';
    ctx.fillText('100%', legendX + legendWidth + 10, legendY + 16);

    return canvas.encode('png'); // Возвращает буфер
}

async function drawYear(data, backgroundPath) {
    const { year, days, routine = {} } = data;
    
    // Параметры
    const width = 1400; // Шире для года
    const height = 700;
    const canvas = createCanvas(width, height);
    const ctx = canvas.getContext('2d');

    // Фон
    if (backgroundPath && fs.existsSync(backgroundPath)) {
        try {
            const bgImage = await loadImage(backgroundPath);
            const ratio = Math.max(width / bgImage.width, height / bgImage.height);
            const centerShift_x = (width - bgImage.width * ratio) / 2;
            const centerShift_y = (height - bgImage.height * ratio) / 2;
            ctx.drawImage(bgImage, 0, 0, bgImage.width, bgImage.height, centerShift_x, centerShift_y, bgImage.width * ratio, bgImage.height * ratio);
            
            ctx.fillStyle = catppuccin.overlay;
            ctx.fillRect(0, 0, width, height);
        } catch(e) { 
            ctx.fillStyle = catppuccin.base;
            ctx.fillRect(0, 0, width, height);
        }
    } else {
        ctx.fillStyle = catppuccin.base;
        ctx.fillRect(0, 0, width, height);
    }

    const padding = 40;
    const labelWidth = 30;
    const topLabelHeight = 30;
    
    // 53 недели
    const weeks = 53;
    const availableWidth = width - (padding * 2) - labelWidth;
    const cellSize = Math.floor(availableWidth / weeks);
    const boxSize = cellSize - 3; // отступ между ячейками
    
    // Расчёт вертикального центрирования
    const headerHeight = 46; // Заголовок с годом
    const monthLabelHeight = 20; // Подписи месяцев
    const gridHeight = 7 * cellSize; // 7 дней недели
    const totalContentHeight = headerHeight + monthLabelHeight + gridHeight;
    const verticalOffset = (height - totalContentHeight) / 2;
    
    // Заголовок (центрирован вертикально)
    ctx.fillStyle = catppuccin.text;
    ctx.font = 'bold 36px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(String(year), width / 2, verticalOffset + 30);

    const startX = padding + labelWidth;
    const startY = verticalOffset + headerHeight + monthLabelHeight;

    // Подписи дней недели слева
    ctx.fillStyle = catppuccin.subtext0;
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'right';
    ['Пн', '', 'Ср', '', 'Пт', '', 'Вс'].forEach((d, i) => {
        if(d) ctx.fillText(d, padding + 20, startY + i * cellSize + boxSize - 2);
    });

    const startDate = new Date(year, 0, 1);
    const firstMonday = new Date(startDate);
    const dayOfWeek = firstMonday.getDay() || 7;
    firstMonday.setDate(firstMonday.getDate() - (dayOfWeek - 1));

    let currentDate = new Date(firstMonday);
    let lastMonth = -1;
    const today = new Date();
    const todayStr = today.toISOString().split('T')[0];

    for (let w = 0; w < weeks; w++) {
        // Подписи месяцев
        const checkDate = new Date(currentDate);
        checkDate.setDate(checkDate.getDate() + 7);
        if (currentDate.getMonth() !== lastMonth && currentDate.getFullYear() === year) {
            ctx.fillStyle = catppuccin.subtext0;
            ctx.textAlign = 'left';
            ctx.fillText(monthNamesShort[currentDate.getMonth()], startX + w * cellSize, startY - 10);
            lastMonth = currentDate.getMonth();
        }

        for (let d = 0; d < 7; d++) {
            const dateStr = currentDate.toISOString().split('T')[0];
            const isCurrentYear = currentDate.getFullYear() === year;
            const percent = days[dateStr];
            const isFuture = currentDate > today;
            const isToday = dateStr === todayStr;
            const hasRoutine = routine[dateStr] && routine[dateStr].total > 0;

            const x = startX + w * cellSize;
            const y = startY + d * cellSize;

            if (isCurrentYear) {
                let color = getColorByPercent(percent);
                ctx.globalAlpha = 1.0;

                if (isFuture) {
                    color = catppuccin.surface0;
                    ctx.globalAlpha = 0.4;
                } else if (percent === null || percent === undefined) {
                    color = catppuccin.surface0;
                    ctx.globalAlpha = 0.3; // Пустые прошедшие дни тусклые
                }

                ctx.fillStyle = color;
                ctx.beginPath();
                ctx.roundRect(x, y, boxSize, boxSize, 2);
                ctx.fill();
                ctx.globalAlpha = 1.0;

                if (isToday) {
                    ctx.strokeStyle = catppuccin.blue;
                    ctx.lineWidth = 2;
                    ctx.stroke();
                }

                if (hasRoutine) {
                    ctx.fillStyle = catppuccin.lavender;
                    // Маленькая точка или полоска для рутины
                    ctx.fillRect(x + boxSize/2 - 1, y + boxSize - 4, 2, 2);
                }
            }

            currentDate.setDate(currentDate.getDate() + 1);
        }
    }

    return canvas.encode('png');
}

// --- Маршруты ---

app.get('/screenshot', async (req, res) => {
    try {
        const t0 = performance.now();
        const data = JSON.parse(req.query.data);
        const buffer = await drawMonth(data, data.background);
        const t1 = performance.now();
        console.log(`Month generated: ${(t1 - t0).toFixed(2)}ms`); // Вывод времени в консоль
        
        res.set('Content-Type', 'image/png');
        res.send(buffer);
    } catch (error) {
        console.error(error);
        res.status(500).send('Error');
    }
});

app.get('/screenshot-year', async (req, res) => {
    try {
        const t0 = performance.now();
        const data = JSON.parse(req.query.data);
        const buffer = await drawYear(data, data.background);
        const t1 = performance.now();
        console.log(`Year generated: ${(t1 - t0).toFixed(2)}ms`);
        
        res.set('Content-Type', 'image/png');
        res.send(buffer);
    } catch (error) {
        console.error(error);
        res.status(500).send('Error');
    }
});

// === ALCHEMIST GAME MAP ===

// Path to SVG icons
const gameIconsPath = path.join(__dirname, 'game_icons');

// Element icon files
const elementIconFiles = {
    'water': 'water.svg',
    'fire': 'fire.svg',
    'earth': 'earth.svg',
    'air': 'air.svg',
    'electricity': 'electricity.svg',
    'steam': 'steam.svg',
    'mud': 'mud.svg',
    'dust': 'dust.svg',
    'lava': 'lava.svg',
    'lightning': 'lightning.svg',
    'plasma': 'plasma.svg',
    'ice': 'ice.svg',
    'metal': 'metal.svg',
    'glass': 'glass.svg',
    'energy': 'energy.svg'
};

// Cache for loaded icons
const iconCache = {};

// Load SVG icon as image
async function loadElementIcon(element) {
    if (iconCache[element]) return iconCache[element];
    
    const iconFile = elementIconFiles[element];
    if (!iconFile) return null;
    
    const iconPath = path.join(gameIconsPath, iconFile);
    if (!fs.existsSync(iconPath)) return null;
    
    try {
        const img = await loadImage(iconPath);
        iconCache[element] = img;
        return img;
    } catch (e) {
        console.error(`Failed to load icon for ${element}:`, e);
        return null;
    }
}

// Text fallback icons
const elementIcons = {
    'water': '~',
    'fire': '*',
    'earth': '#',
    'air': '°',
    'electricity': '!',
    'steam': '≈',
    'mud': '%',
    'dust': '·',
    'lava': '@',
    'lightning': 'Z',
    'plasma': '+',
    'ice': '❄',
    'metal': '⚙',
    'glass': '◇',
    'energy': '★'
};

const elementColors = {
    'water': '#89b4fa',
    'fire': '#f38ba8',
    'earth': '#a6714e',
    'air': '#94e2d5',
    'electricity': '#f9e2af',
    'steam': '#9399b2',
    'mud': '#7c5c3c',
    'dust': '#bac2de',
    'lava': '#fab387',
    'lightning': '#f9e2af',
    'plasma': '#cba6f7',
    'ice': '#74c7ec',
    'metal': '#9399b2',
    'glass': '#b4befe',
    'energy': '#f5e0dc'
};

async function drawGameMap(data, backgroundPath) {
    const { playerX, playerY, tiles, inventory, mana, maxMana, coins, moves } = data;
    const selectedElements = data.selectedElements || []; // Elements selected for crafting
    
    // Preload all unique element icons
    const uniqueElements = [...new Set(Object.values(tiles || {}))].filter(Boolean);
    const loadedIcons = {};
    for (const elem of uniqueElements) {
        loadedIcons[elem] = await loadElementIcon(elem);
    }
    // Also load inventory icons
    for (const elem of Object.keys(inventory || {})) {
        if (!loadedIcons[elem]) {
            loadedIcons[elem] = await loadElementIcon(elem);
        }
    }
    
    // Load stat icons
    const statIcons = {};
    for (const name of ['mana', 'position', 'coins', 'moves']) {
        try {
            const iconPath = path.join(__dirname, 'game_icons', `${name}.svg`);
            if (fs.existsSync(iconPath)) {
                statIcons[name] = await loadImage(iconPath);
            }
        } catch (e) {}
    }
    
    // Map size - smaller for better telegram display
    const width = 600;
    const height = 600;
    const canvas = createCanvas(width, height);
    const ctx = canvas.getContext('2d');
    
    // === WOODEN PALETTE ===
    const wood = {
        darkBrown: '#2a1f18',
        mediumBrown: '#4a3828',
        lightBrown: '#6b5038',
        tan: '#8b6848',
        cream: '#d4c4a8',
        gold: '#c9a227',
        darkGold: '#8b7020',
        parchment: '#f4e4bc',
        ink: '#1a1209',
        border: '#3a2a1a',
        shadow: '#1a120a'
    };
    
    // Background - wooden board
    const bgGradient = ctx.createRadialGradient(width/2, height/2, 0, width/2, height/2, width * 0.8);
    bgGradient.addColorStop(0, '#3d2e1f');
    bgGradient.addColorStop(0.5, '#2d1f14');
    bgGradient.addColorStop(1, '#1a120a');
    ctx.fillStyle = bgGradient;
    ctx.fillRect(0, 0, width, height);
    
    // Wood grain texture
    ctx.globalAlpha = 0.08;
    for (let i = 0; i < height; i += 3) {
        const offset = Math.sin(i * 0.05) * 20;
        ctx.strokeStyle = i % 6 === 0 ? '#1a1209' : '#4a3728';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(0, i);
        ctx.bezierCurveTo(width * 0.25, i + offset, width * 0.75, i - offset, width, i);
        ctx.stroke();
    }
    ctx.globalAlpha = 1.0;
    
    // Camera offset for scrolling (0,0 means centered on player)
    const cameraOffsetX = data.cameraX || 0;
    const cameraOffsetY = data.cameraY || 0;
    
    // Hexagon parameters - FLAT-TOP layout (size from data or default)
    const hexSize = data.hexSize || 32;
    const hexWidth = hexSize * 2;
    const hexHeight = Math.sqrt(3) * hexSize;
    const horizSpacing = hexWidth * 0.75;
    const vertSpacing = hexHeight;
    
    // Center of screen (camera position)
    const viewCenterX = playerX + cameraOffsetX;
    const viewCenterY = playerY + cameraOffsetY;
    const centerX = width / 2;
    const centerY = height / 2;
    
    // Calculate visible range to fill screen
    const colsNeeded = Math.ceil(width / horizSpacing) + 4;
    const rowsNeeded = Math.ceil(height / vertSpacing) + 4;
    const halfCols = Math.floor(colsNeeded / 2);
    const halfRows = Math.floor(rowsNeeded / 2);
    
    // Draw hexagon helper - FLAT-TOP (starts at angle 0)
    function drawHexagon(cx, cy, size) {
        ctx.beginPath();
        for (let i = 0; i < 6; i++) {
            const angle = (Math.PI / 3) * i; // flat-top: starts at 0
            const hx = cx + size * Math.cos(angle);
            const hy = cy + size * Math.sin(angle);
            if (i === 0) ctx.moveTo(hx, hy);
            else ctx.lineTo(hx, hy);
        }
        ctx.closePath();
    }
    
    // Draw all visible hexes
    for (let dq = -halfCols; dq <= halfCols; dq++) {
        for (let dr = -halfRows; dr <= halfRows; dr++) {
            // Axial to world coordinates (relative to camera center)
            const worldX = viewCenterX + dq;
            const worldY = viewCenterY + dr;
            
            // Axial to pixel (FLAT-TOP hexagons)
            // For flat-top: x shifts by 3/4 width, y shifts by height with offset on odd columns
            // IMPORTANT: Use worldX (absolute coordinate) for offset calculation, not dq (relative)
            // This must match the movement logic in gameDir.py which uses player's absolute x
            // Odd columns are offset DOWN (+vertSpacing/2) to match "odd-q" offset movement logic
            const screenX = centerX + (dq * horizSpacing);
            const screenY = centerY - (dr * vertSpacing) + (Math.abs(worldX) % 2 === 1 ? vertSpacing / 2 : 0);
            
            // Skip if too far from screen
            if (screenX < -hexSize || screenX > width + hexSize || 
                screenY < -hexSize || screenY > height + hexSize) continue;
            
            const tileKey = `${worldX},${worldY}`;
            const tileData = tiles[tileKey];
            const element = tileData ? tileData.element : null;
            const quantity = tileData ? tileData.quantity : 0;
            const isPlayerPos = worldX === playerX && worldY === playerY;
            
            // Calculate distance from center for subtle fade effect
            const distFromCenter = Math.sqrt(dq * dq + dr * dr);
            const maxDist = Math.max(halfCols, halfRows);
            const fadeFactor = 1 - (distFromCenter / maxDist) * 0.3;
            
            // ALL hexes have wooden background
            ctx.globalAlpha = fadeFactor;
            
            // Wood grain gradient for hex
            const hexGradient = ctx.createLinearGradient(
                screenX - hexSize, screenY - hexSize,
                screenX + hexSize, screenY + hexSize
            );
            hexGradient.addColorStop(0, wood.lightBrown);
            hexGradient.addColorStop(0.3, wood.mediumBrown);
            hexGradient.addColorStop(0.7, wood.mediumBrown);
            hexGradient.addColorStop(1, wood.darkBrown);
            
            ctx.fillStyle = hexGradient;
            drawHexagon(screenX, screenY, hexSize - 2);
            ctx.fill();
            
            // Carved border (dark inset)
            ctx.strokeStyle = wood.shadow;
            ctx.lineWidth = 2;
            ctx.stroke();
            
            // Inner light edge (carved effect)
            drawHexagon(screenX, screenY, hexSize - 4);
            ctx.strokeStyle = 'rgba(255, 235, 200, 0.15)';
            ctx.lineWidth = 1;
            ctx.stroke();
            
            ctx.globalAlpha = 1.0;
            
            // Player position highlight
            if (isPlayerPos) {
                drawHexagon(screenX, screenY, hexSize - 1);
                ctx.strokeStyle = wood.gold;
                ctx.lineWidth = 3;
                ctx.stroke();
            }
            
            // Draw ENGRAVED element symbol
            if (element) {
                const elemColor = elementColors[element] || '#89b4fa';
                const iconImg = loadedIcons[element];
                const iconSize = hexSize * 0.7;
                
                // Engraved shadow (offset dark)
                ctx.globalAlpha = 0.5;
                if (iconImg) {
                    ctx.drawImage(
                        iconImg,
                        screenX - iconSize / 2 + 1,
                        screenY - iconSize / 2 - 2,
                        iconSize,
                        iconSize
                    );
                }
                
                // Main icon with color tint
                ctx.globalAlpha = 0.9;
                if (iconImg) {
                    ctx.drawImage(
                        iconImg,
                        screenX - iconSize / 2,
                        screenY - iconSize / 2 - 3,
                        iconSize,
                        iconSize
                    );
                } else {
                    // Fallback text - engraved style
                    const icon = elementIcons[element] || '?';
                    ctx.font = `bold ${hexSize * 0.5}px sans-serif`;
                    ctx.textAlign = 'center';
                    ctx.textBaseline = 'middle';
                    // Shadow
                    ctx.fillStyle = wood.shadow;
                    ctx.fillText(icon, screenX + 1, screenY - 2);
                    // Main
                    ctx.fillStyle = elemColor;
                    ctx.fillText(icon, screenX, screenY - 3);
                }
                ctx.globalAlpha = 1.0;
                
                // Quantity badge
                if (quantity > 1) {
                    ctx.font = 'bold 10px sans-serif';
                    ctx.textAlign = 'center';
                    ctx.textBaseline = 'middle';
                    // Badge background
                    ctx.fillStyle = wood.darkBrown;
                    ctx.beginPath();
                    ctx.arc(screenX, screenY + hexSize * 0.35, 9, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.strokeStyle = wood.border;
                    ctx.lineWidth = 1;
                    ctx.stroke();
                    // Badge text
                    ctx.fillStyle = wood.parchment;
                    ctx.fillText(quantity > 99 ? '99+' : String(quantity), screenX, screenY + hexSize * 0.35);
                }
            }
        }
    }
    
    // === TOP STATS BAR - Wooden plank style ===
    
    // Helper function to draw wooden plank
    function drawWoodenPlank(x, y, w, h, r) {
        // Main plank body
        const plankGradient = ctx.createLinearGradient(x, y, x, y + h);
        plankGradient.addColorStop(0, wood.lightBrown);
        plankGradient.addColorStop(0.3, wood.mediumBrown);
        plankGradient.addColorStop(0.7, wood.mediumBrown);
        plankGradient.addColorStop(1, wood.darkBrown);
        
        ctx.beginPath();
        ctx.roundRect(x, y, w, h, r);
        ctx.fillStyle = plankGradient;
        ctx.fill();
        
        // Wood grain lines
        ctx.globalAlpha = 0.15;
        for (let i = 0; i < 3; i++) {
            const ly = y + (h / 4) * (i + 1);
            ctx.strokeStyle = wood.darkBrown;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(x + 5, ly);
            ctx.lineTo(x + w - 5, ly + (Math.random() - 0.5) * 3);
            ctx.stroke();
        }
        ctx.globalAlpha = 1.0;
        
        // Border - carved edge
        ctx.strokeStyle = wood.darkBrown;
        ctx.lineWidth = 2;
        ctx.stroke();
        
        // Inner highlight
        ctx.beginPath();
        ctx.roundRect(x + 2, y + 2, w - 4, h - 4, r - 1);
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
        ctx.lineWidth = 1;
        ctx.stroke();
    }
    
    // Draw nail/rivet decoration
    function drawNail(x, y) {
        ctx.beginPath();
        ctx.arc(x, y, 3, 0, Math.PI * 2);
        ctx.fillStyle = '#3a3a3a';
        ctx.fill();
        ctx.beginPath();
        ctx.arc(x - 1, y - 1, 1, 0, Math.PI * 2);
        ctx.fillStyle = '#6a6a6a';
        ctx.fill();
    }
    
    const statY = 8;
    const statH = 36;
    const statR = 6;
    const padding = 8;
    
    // Calculate equal spacing for 4 boxes
    const boxCount = 4;
    const totalPadding = padding * (boxCount + 1);
    const boxWidth = (width - totalPadding) / boxCount;
    
    // Box 1: Mana
    const box1X = padding;
    drawWoodenPlank(box1X, statY, boxWidth, statH, statR);
    drawNail(box1X + 8, statY + statH/2);
    drawNail(box1X + boxWidth - 8, statY + statH/2);
    if (statIcons.mana) {
        ctx.drawImage(statIcons.mana, box1X + 12, statY + 6, 24, 24);
    }
    ctx.font = 'bold 13px sans-serif';
    ctx.fillStyle = wood.parchment;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(`${mana}/${maxMana}`, box1X + boxWidth/2 + 10, statY + statH/2);
    
    // Box 2: Position
    const box2X = padding * 2 + boxWidth;
    drawWoodenPlank(box2X, statY, boxWidth, statH, statR);
    drawNail(box2X + 8, statY + statH/2);
    drawNail(box2X + boxWidth - 8, statY + statH/2);
    if (statIcons.position) {
        ctx.drawImage(statIcons.position, box2X + 12, statY + 6, 24, 24);
    }
    ctx.fillStyle = wood.parchment;
    ctx.fillText(`${playerX}, ${playerY}`, box2X + boxWidth/2 + 10, statY + statH/2);
    
    // Box 3: Coins
    const box3X = padding * 3 + boxWidth * 2;
    drawWoodenPlank(box3X, statY, boxWidth, statH, statR);
    drawNail(box3X + 8, statY + statH/2);
    drawNail(box3X + boxWidth - 8, statY + statH/2);
    if (statIcons.coins) {
        ctx.drawImage(statIcons.coins, box3X + 12, statY + 6, 24, 24);
    }
    ctx.fillStyle = wood.gold;
    ctx.fillText(`${coins}`, box3X + boxWidth/2 + 10, statY + statH/2);
    
    // Box 4: Moves
    const box4X = padding * 4 + boxWidth * 3;
    drawWoodenPlank(box4X, statY, boxWidth, statH, statR);
    drawNail(box4X + 8, statY + statH/2);
    drawNail(box4X + boxWidth - 8, statY + statH/2);
    if (statIcons.moves) {
        ctx.drawImage(statIcons.moves, box4X + 12, statY + 6, 24, 24);
    }
    ctx.fillStyle = wood.parchment;
    ctx.fillText(`${moves}`, box4X + boxWidth/2 + 10, statY + statH/2);
    
    // === BOTTOM INVENTORY BAR - Wooden shelf style ===
    const bottomH = 65;
    const bottomY = height - bottomH;
    
    // Main shelf plank
    const shelfGradient = ctx.createLinearGradient(0, bottomY, 0, height);
    shelfGradient.addColorStop(0, wood.mediumBrown);
    shelfGradient.addColorStop(0.2, wood.lightBrown);
    shelfGradient.addColorStop(0.8, wood.mediumBrown);
    shelfGradient.addColorStop(1, wood.darkBrown);
    ctx.fillStyle = shelfGradient;
    ctx.fillRect(0, bottomY, width, bottomH);
    
    // Wood grain on shelf
    ctx.globalAlpha = 0.1;
    for (let i = 0; i < 5; i++) {
        const ly = bottomY + 10 + i * 12;
        ctx.strokeStyle = wood.darkBrown;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(0, ly);
        ctx.lineTo(width, ly + (Math.random() - 0.5) * 4);
        ctx.stroke();
    }
    ctx.globalAlpha = 1.0;
    
    // Top edge highlight
    ctx.strokeStyle = wood.tan;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(0, bottomY);
    ctx.lineTo(width, bottomY);
    ctx.stroke();
    
    // Decorative nails along top edge
    for (let i = 0; i < 8; i++) {
        drawNail(40 + i * 75, bottomY + 8);
    }
    
    // Inventory label - carved/burned into wood
    ctx.font = 'bold 14px sans-serif';
    ctx.fillStyle = wood.darkBrown;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('Инвентарь', 16, height - 32);
    ctx.fillStyle = wood.parchment;
    ctx.fillText('Инвентарь', 15, height - 33);
    
    // Draw inventory items
    const invItems = Object.entries(inventory || {}).slice(0, 10);
    let invX = 110;
    
    if (invItems.length === 0) {
        ctx.fillStyle = wood.tan;
        ctx.fillText('Пусто', invX, height - 32);
    } else {
        const invIconSize = 28;
        for (const [elem, qty] of invItems) {
            const iconImg = loadedIcons[elem];
            const elemColor = elementColors[elem] || wood.tan;
            const isSelected = selectedElements.includes(elem);
            
            // Small wooden frame for each item (highlighted if selected)
            ctx.fillStyle = isSelected ? wood.gold : wood.darkBrown;
            ctx.beginPath();
            ctx.roundRect(invX - 4, height - 48, invIconSize + 8, invIconSize + 8, 4);
            ctx.fill();
            ctx.strokeStyle = isSelected ? '#ffffff' : wood.tan;
            ctx.lineWidth = isSelected ? 2 : 1;
            ctx.stroke();
            
            if (iconImg) {
                ctx.drawImage(
                    iconImg,
                    invX,
                    height - 44,
                    invIconSize,
                    invIconSize
                );
                // Quantity badge
                ctx.fillStyle = wood.darkBrown;
                ctx.beginPath();
                ctx.arc(invX + invIconSize, height - 20, 10, 0, Math.PI * 2);
                ctx.fill();
                ctx.strokeStyle = isSelected ? '#ffffff' : wood.gold;
                ctx.lineWidth = 1;
                ctx.stroke();
                ctx.fillStyle = wood.parchment;
                ctx.font = 'bold 10px sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText(`${qty}`, invX + invIconSize, height - 19);
                invX += invIconSize + 22;
            } else {
                const icon = elementIcons[elem] || '?';
                ctx.fillStyle = elemColor;
                ctx.font = 'bold 18px sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText(icon, invX + invIconSize/2, height - 30);
                ctx.fillStyle = wood.parchment;
                ctx.font = 'bold 10px sans-serif';
                ctx.fillText(`${qty}`, invX + invIconSize/2, height - 14);
                invX += invIconSize + 20;
            }
        }
    }
    
    return canvas.encode('png');
}

// Add JSON body parser
app.use(express.json({ limit: '10mb' }));

app.post('/screenshot-game-map', async (req, res) => {
    try {
        const t0 = performance.now();
        const data = req.body;
        const buffer = await drawGameMap(data, data.background);
        const t1 = performance.now();
        console.log(`Game map generated: ${(t1 - t0).toFixed(2)}ms`);
        
        res.set('Content-Type', 'image/png');
        res.send(buffer);
    } catch (error) {
        console.error('Game map error:', error);
        res.status(500).send('Error');
    }
});

// Legacy GET endpoint (for small requests)
app.get('/screenshot-game-map', async (req, res) => {
    try {
        const t0 = performance.now();
        const data = JSON.parse(req.query.data);
        const buffer = await drawGameMap(data, data.background);
        const t1 = performance.now();
        console.log(`Game map generated: ${(t1 - t0).toFixed(2)}ms`);
        
        res.set('Content-Type', 'image/png');
        res.send(buffer);
    } catch (error) {
        console.error('Game map error:', error);
        res.status(500).send('Error');
    }
});

app.listen(port, () => {
    console.log(`Canvas Generator running on port ${port}`);
});