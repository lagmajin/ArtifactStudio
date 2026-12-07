"use strict";

const fps = 30;
const riseFrames = 9;
const radius = 36;
const background = [17, 24, 39];
const targets = [
  { x: 135, y: 350, rgb: [83, 219, 195] },
  { x: 302, y: 175, rgb: [244, 172, 101] },
  { x: 465, y: 320, rgb: [152, 181, 255] },
  { x: 647, y: 181, rgb: [232, 153, 221] },
  { x: 820, y: 343, rgb: [225, 236, 139] },
];
const sample = [
  { x: 50, y: 430, ms: 0 },
  { x: 135, y: 350, ms: 200 },
  { x: 302, y: 175, ms: 750 },
  { x: 465, y: 320, ms: 980 },
  { x: 647, y: 181, ms: 1550 },
  { x: 820, y: 343, ms: 1720 },
];

function firstContact(from, to, target) {
  const x = from.x - target.x;
  const y = from.y - target.y;
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const outside = x * x + y * y - radius * radius;
  if (outside <= 0) return 0;
  const lengthSquared = dx * dx + dy * dy;
  if (lengthSquared === 0) return null;
  const dot = x * dx + y * dy;
  const discriminant = dot * dot - lengthSquared * outside;
  if (discriminant < 0) return null;
  const fraction = (-dot - Math.sqrt(discriminant)) / lengthSquared;
  return fraction >= 0 && fraction <= 1 ? fraction : null;
}

function schedule(points) {
  if (!points.length) return [];
  return targets.flatMap((target, index) => {
    for (let i = 0; i < points.length; i++) {
      const from = points[Math.max(0, i - 1)];
      const to = points[i];
      const contact = firstContact(from, to, target);
      if (contact !== null) {
        const ms = from.ms + (to.ms - from.ms) * contact;
        return [{ ...target, index, ms, frame: Math.round(ms * fps / 1000) }];
      }
    }
    return [];
  }).sort((a, b) => a.ms - b.ms || a.index - b.index);
}

function makeProject(events, duration) {
  const id = "550a0622-2a63-4be8-bdc1-0700c07b1c0";
  return {
    version: "1.1",
    minVersion: "1.0",
    name: "Stroke Trigger",
    compositions: [{
      id: id + "0",
      name: "Stroke Trigger",
      width: 960,
      height: 540,
      frameRate: fps,
      frameRange: { start: 0, end: duration - 1 },
      backgroundColor: colorFields(background),
      layers: events.map(({ index, x, y, frame, rgb }) => ({
        id: id + (index + 1),
        name: `図形 ${index + 1}`,
        layerType: "Shape",
        isVisible: true,
        inPoint: frame,
        outPoint: duration,
        shapeType: 1,
        shapeWidth: radius * 2,
        shapeHeight: radius * 2,
        fillR: rgb[0] / 255,
        fillG: rgb[1] / 255,
        fillB: rgb[2] / 255,
        transform: {
          channelSchema: 1,
          channels: {
            "transform.position.x": { value: x },
            "transform.position.y": {
              value: y,
              keyframes: [
                { timeValue: frame, timeScale: fps, value: y + 28 },
                { timeValue: frame + riseFrames, timeScale: fps, value: y },
              ],
            },
            "transform.anchor.x": { value: radius },
            "transform.anchor.y": { value: radius },
          },
        },
      })),
    }],
  };
}

function colorFields([r, g, b]) {
  return { r: r / 255, g: g / 255, b: b / 255, a: 1 };
}

const stage = document.querySelector("#stage");
const context = stage.getContext("2d");
const frameControl = document.querySelector("#frame");
const play = document.querySelector("#play");
const download = document.querySelector("#download");
const order = document.querySelector("#order");
const status = document.querySelector("#status");
const position = document.querySelector("#position");
let points = [];
let events = [];
let pointer = null;
let strokeStart = 0;
let animation = 0;
let duration = 0;

function draw(frame, editing = false) {
  context.fillStyle = `rgb(${background.join(",")})`;
  context.fillRect(0, 0, stage.width, stage.height);
  if (editing || !events.length) {
    context.strokeStyle = "#8aabcd";
    context.lineWidth = 3;
    context.beginPath();
    points.forEach(({ x, y }, i) => i ? context.lineTo(x, y) : context.moveTo(x, y));
    context.stroke();
  }
  for (const [index, target] of targets.entries()) {
    const hit = events.find(event => event.index === index);
    const visible = hit && frame >= hit.frame;
    const offset = visible && !editing ? 28 * Math.max(0, 1 - (frame - hit.frame) / riseFrames) : 0;
    context.beginPath();
    context.arc(target.x, target.y + offset, radius, 0, Math.PI * 2);
    if (visible && !editing) {
      context.fillStyle = `rgb(${target.rgb.join(",")})`;
      context.fill();
    } else if (editing || !events.length) {
      context.strokeStyle = `rgb(${target.rgb.join(",")})`;
      context.stroke();
    }
  }
  frameControl.value = frame;
  position.textContent = `${frame}f`;
}

function stop() {
  cancelAnimationFrame(animation);
}

function finish(nextPoints) {
  stop();
  points = nextPoints;
  events = schedule(points);
  duration = events.length ? events.at(-1).frame + riseFrames + fps : 0;
  frameControl.max = Math.max(0, duration - 1);
  frameControl.disabled = play.disabled = download.disabled = !duration;
  const items = events.map(({ frame, index }) => {
    const item = document.createElement("li");
    item.textContent = `図形 ${index + 1} · ${frame}f`;
    return item;
  });
  order.replaceChildren(...items);
  status.textContent = duration
    ? `${events.length} 個の図形 · ${fps} fps · ${duration}f`
    : points.length ? "図形を通るように一筆描いてください。" : "";
  draw(0, true);
}

function record(event) {
  const rect = stage.getBoundingClientRect();
  points.push({
    x: (event.clientX - rect.left) * stage.width / rect.width,
    y: (event.clientY - rect.top) * stage.height / rect.height,
    ms: Math.max(0, event.timeStamp - strokeStart),
  });
}

function cancelStroke() {
  if (pointer === null) return;
  const captured = pointer;
  pointer = null;
  if (stage.hasPointerCapture(captured)) stage.releasePointerCapture(captured);
}

stage.addEventListener("pointerdown", event => {
  if (pointer !== null || event.button !== 0) return;
  finish([]);
  pointer = event.pointerId;
  strokeStart = event.timeStamp;
  stage.setPointerCapture(pointer);
  record(event);
  draw(0, true);
});
stage.addEventListener("pointermove", event => {
  if (pointer !== event.pointerId) return;
  record(event);
  draw(0, true);
});
stage.addEventListener("pointerup", event => {
  if (pointer !== event.pointerId) return;
  record(event);
  pointer = null;
  finish(points);
});
stage.addEventListener("lostpointercapture", event => {
  if (pointer !== event.pointerId) return;
  pointer = null;
  finish([]);
});

document.querySelector("#sample").addEventListener("click", () => {
  cancelStroke();
  finish(sample);
});
document.querySelector("#clear").addEventListener("click", () => {
  cancelStroke();
  finish([]);
});
frameControl.addEventListener("input", () => {
  stop();
  draw(frameControl.valueAsNumber);
});
play.addEventListener("click", () => {
  stop();
  const start = performance.now();
  function tick(now) {
    const frame = Math.min(duration - 1, Math.floor(Math.max(0, now - start) * fps / 1000));
    draw(frame);
    if (frame < duration - 1) animation = requestAnimationFrame(tick);
  }
  animation = requestAnimationFrame(tick);
});
download.addEventListener("click", () => {
  const blob = new Blob([JSON.stringify(makeProject(events, duration), null, 2) + "\n"], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "stroke-trigger.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
finish([]);
