const canvas = document.querySelector(".trident-background");
const context = canvas.getContext("2d");
const logo = document.querySelector(".product-title img");
const compact = matchMedia("(max-width: 56rem)");
const interactive = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");

const restingOpacity = 0.055;
let marks = [];
let pointer = null;
let frame = null;

function draw() {
  frame = null;
  context.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
  let fading = false;
  for (const mark of marks) {
    const distance = pointer ? Math.hypot(mark.x - pointer.x, mark.y - pointer.y) : Infinity;
    const target = restingOpacity + 0.11 * Math.max(0, 1 - distance / 145);
    if (Math.abs(target - mark.opacity) < 0.002) {
      mark.opacity = target;
    } else {
      mark.opacity += (target - mark.opacity) * 0.16;
      fading = true;
    }
    context.globalAlpha = mark.opacity;
    context.drawImage(logo, mark.x - mark.size / 2, mark.y - mark.size / 2, mark.size, mark.size);
  }
  if (fading) scheduleDraw();
}

function scheduleDraw() {
  if (frame === null) frame = requestAnimationFrame(draw);
}

function layout() {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const scale = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  context.setTransform(scale, 0, 0, scale, 0, 0);
  marks = [];
  pointer = null;
  const size = compact.matches ? 24 : 34;
  const spacing = compact.matches ? 68 : 92;
  const inset = Math.min(34, height / 4);
  const rows = Math.max(2, Math.round((height - inset * 2) / 82) + 1);
  for (let row = 0; row < rows; row += 1) {
    const y = inset + row * (height - inset * 2) / (rows - 1);
    for (let x = 27 + (row % 2) * 24; x < width; x += spacing) {
      marks.push({ x, y, size, opacity: restingOpacity });
    }
  }
  scheduleDraw();
}

function clearPointer() {
  if (!pointer) return;
  pointer = null;
  scheduleDraw();
}

if (context) {
  logo.decode().then(() => {
    layout();
    window.addEventListener("resize", layout);
    interactive.addEventListener("change", layout);
    window.addEventListener("pointermove", event => {
      if (!interactive.matches || compact.matches || event.pointerType === "touch") return;
      pointer = { x: event.clientX, y: event.clientY };
      scheduleDraw();
    }, { passive: true });
    document.documentElement.addEventListener("pointerleave", clearPointer);
    window.addEventListener("blur", clearPointer);
  }).catch(() => {});
}
