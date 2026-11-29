import {
  createGeometryBuffers,
  createSceneLines,
  rebuildFrustumGeometry,
} from './frustum-geometry.js';

const canvas = document.querySelector('#viewport');
const errorMessage = document.querySelector('#error-message');
const status = document.querySelector('#renderer-status');
const sizeLabel = document.querySelector('#viewport-size');
const initialView = applyUrlState();
const gl = canvas.getContext('webgl2', { antialias: true, alpha: false });

if (!gl) {
  errorMessage.textContent = 'このブラウザーでは WebGL2 を利用できません。WebGL2 対応ブラウザーで開いてください。';
  errorMessage.hidden = false;
  status.textContent = 'WebGL2 unavailable';
} else {
  startViewport(gl);
}

function startViewport(gl) {
  const vertexShader = `#version 300 es
    in vec3 aPosition;
    in vec4 aColor;
    uniform mat4 uViewProjection;
    out vec4 vColor;
    void main() {
      gl_Position = uViewProjection * vec4(aPosition, 1.0);
      vColor = aColor;
    }`;
  const fragmentShader = `#version 300 es
    precision highp float;
    in vec4 vColor;
    out vec4 outColor;
    void main() { outColor = vColor; }`;

  const program = createProgram(gl, vertexShader, fragmentShader);
  if (!program) {
    errorMessage.textContent = 'WebGL2 シェーダーの初期化に失敗しました。';
    errorMessage.hidden = false;
    status.textContent = 'Shader initialization failed';
    return;
  }

  const locations = {
    position: gl.getAttribLocation(program, 'aPosition'),
    color: gl.getAttribLocation(program, 'aColor'),
    viewProjection: gl.getUniformLocation(program, 'uViewProjection'),
  };
  const lineBuffer = gl.createBuffer();
  const fillBuffer = gl.createBuffer();
  const sceneBuffer = gl.createBuffer();
  const geometry = createGeometryBuffers();
  const scene = createSceneLines();
  const sceneViewProjection = new Float32Array(16);
  const viewMatrix = new Float32Array(16);
  const projectionMatrix = new Float32Array(16);
  const eye = new Float32Array(3);
  const target = new Float32Array([initialView.targetX, initialView.targetY, initialView.targetZ]);
  let lastViewportWidth = 0;
  let lastViewportHeight = 0;
  const camera = {
    focalLength: Number(document.querySelector('#focal-length').value),
    apertureWidth: Number(document.querySelector('#aperture-width').value),
    apertureHeight: Number(document.querySelector('#aperture-height').value),
    near: Number(document.querySelector('#clip-near').value),
    far: Number(document.querySelector('#clip-far').value),
    model: document.querySelector('#camera-model').value,
  };
  const view = { ...initialView };
  let displayMode = document.querySelector('#display-mode').value;
  const modelDescription = document.querySelector('#model-description');
  const modelDescriptions = {
    compact: '小さなボディと短いレンズで、混雑したシーンでも視野を読みやすくします。',
    nuke: '面取りしたボディと段付きレンズ。天面のシアンのマークでカメラの上方向が分かります。',
    cinema: 'トップハンドル、EVF、レンズリング、マットボックスを備えた実機寄りの案です。',
  };
  let framePending = 0;
  let pointer = null;

  gl.bindBuffer(gl.ARRAY_BUFFER, sceneBuffer);
  gl.bufferData(gl.ARRAY_BUFFER, scene.data, gl.STATIC_DRAW);
  gl.bindBuffer(gl.ARRAY_BUFFER, lineBuffer);
  gl.bufferData(gl.ARRAY_BUFFER, geometry.lines.byteLength, gl.DYNAMIC_DRAW);
  gl.bindBuffer(gl.ARRAY_BUFFER, fillBuffer);
  gl.bufferData(gl.ARRAY_BUFFER, geometry.fills.byteLength, gl.DYNAMIC_DRAW);

  rebuildFrustumGeometry(geometry, camera);
  uploadGeometry();
  modelDescription.textContent = modelDescriptions[camera.model];
  gl.useProgram(program);
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LEQUAL);
  gl.disable(gl.CULL_FACE);
  status.textContent = 'WebGL2 · display geometry only';

  function uploadGeometry() {
    gl.bindBuffer(gl.ARRAY_BUFFER, lineBuffer);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, geometry.lines);
    gl.bindBuffer(gl.ARRAY_BUFFER, fillBuffer);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, geometry.fills);
  }

  function updateGeometry() {
    rebuildFrustumGeometry(geometry, camera);
    uploadGeometry();
    requestDraw();
  }

  function drawBuffer(buffer, count, mode) {
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.enableVertexAttribArray(locations.position);
    gl.enableVertexAttribArray(locations.color);
    gl.vertexAttribPointer(locations.position, 3, gl.FLOAT, false, 28, 0);
    gl.vertexAttribPointer(locations.color, 4, gl.FLOAT, false, 28, 12);
    gl.drawArrays(mode, 0, count);
  }

  function render() {
    framePending = 0;
    resizeCanvas();
    const aspect = canvas.width / Math.max(1, canvas.height);
    const cp = Math.cos(view.pitch);
    eye[0] = target[0] + Math.sin(view.yaw) * cp * view.distance;
    eye[1] = target[1] + Math.sin(view.pitch) * view.distance;
    eye[2] = target[2] + Math.cos(view.yaw) * cp * view.distance;
    lookAt(viewMatrix, eye, target);
    perspective(projectionMatrix, Math.PI / 4, aspect, 0.03, 200);
    multiply(sceneViewProjection, projectionMatrix, viewMatrix);

    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.09, 0.10, 0.12, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniformMatrix4fv(locations.viewProjection, false, sceneViewProjection);
    drawBuffer(sceneBuffer, scene.count, gl.LINES);

    if (displayMode === 'solid-wire') {
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      drawBuffer(fillBuffer, geometry.fillCount, gl.TRIANGLES);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    }
    drawBuffer(lineBuffer, geometry.lineCount, gl.LINES);
    if (canvas.clientWidth !== lastViewportWidth || canvas.clientHeight !== lastViewportHeight) {
      lastViewportWidth = canvas.clientWidth;
      lastViewportHeight = canvas.clientHeight;
      sizeLabel.textContent = `${lastViewportWidth} × ${lastViewportHeight}`;
    }
  }

  function requestDraw() {
    if (!framePending) framePending = requestAnimationFrame(render);
  }

  function resizeCanvas() {
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2.5);
    const width = Math.max(1, Math.round(canvas.clientWidth * pixelRatio));
    const height = Math.max(1, Math.round(canvas.clientHeight * pixelRatio));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
  }

  function readControls() {
    camera.focalLength = readNumber('#focal-length', 50, 18, 135);
    camera.apertureWidth = readNumber('#aperture-width', 24.576, 10, 36);
    camera.apertureHeight = readNumber('#aperture-height', 18.672, 6, 27);
    camera.near = readNumber('#clip-near', 0.1, 0.01, 5);
    camera.far = readNumber('#clip-far', 10, camera.near + 0.05, 30);
    const farInput = document.querySelector('#clip-far');
    if (Number(farInput.value) < camera.far) farInput.value = camera.far.toFixed(2);
    updateGeometry();
  }

  function readNumber(selector, fallback, min, max) {
    const input = document.querySelector(selector);
    const parsed = Number(input.value);
    const value = Number.isFinite(parsed) ? Math.min(max, Math.max(min, parsed)) : fallback;
    if (value !== parsed) input.value = String(value);
    return value;
  }

  document.querySelectorAll('.number-control input').forEach(input => {
    input.addEventListener('input', readControls);
    input.addEventListener('change', readControls);
  });
  document.querySelector('#camera-model').addEventListener('change', event => {
    camera.model = event.currentTarget.value;
    modelDescription.textContent = modelDescriptions[camera.model];
    updateGeometry();
  });
  document.querySelector('#display-mode').addEventListener('change', event => {
    displayMode = event.currentTarget.value;
    requestDraw();
  });
  document.querySelector('#reset-view').addEventListener('click', () => {
    view.yaw = initialView.yaw;
    view.pitch = initialView.pitch;
    view.distance = initialView.distance;
    target[0] = initialView.targetX;
    target[1] = initialView.targetY;
    target[2] = initialView.targetZ;
    requestDraw();
  });

  canvas.addEventListener('contextmenu', event => event.preventDefault());
  canvas.addEventListener('pointerdown', event => {
    if (event.button !== 0 && event.button !== 1 && event.button !== 2) return;
    pointer = { id: event.pointerId, button: event.button, x: event.clientX, y: event.clientY };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', event => {
    if (!pointer || pointer.id !== event.pointerId) return;
    const dx = event.clientX - pointer.x;
    const dy = event.clientY - pointer.y;
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    if (pointer.button === 0) {
      view.yaw += dx * 0.008;
      view.pitch = clamp(view.pitch + dy * 0.008, -1.42, 1.42);
    } else {
      const pan = view.distance * 0.0018;
      const rightX = Math.cos(view.yaw);
      const rightZ = -Math.sin(view.yaw);
      const upX = -Math.sin(view.yaw) * Math.sin(view.pitch);
      const upY = Math.cos(view.pitch);
      const upZ = -Math.cos(view.yaw) * Math.sin(view.pitch);
      target[0] += (-dx * rightX + dy * upX) * pan;
      target[1] += dy * upY * pan;
      target[2] += (-dx * rightZ + dy * upZ) * pan;
    }
    requestDraw();
  });
  function releasePointer(event) {
    if (pointer && pointer.id === event.pointerId) pointer = null;
  }
  canvas.addEventListener('pointerup', releasePointer);
  canvas.addEventListener('pointercancel', releasePointer);
  canvas.addEventListener('lostpointercapture', releasePointer);
  canvas.addEventListener('wheel', event => {
    event.preventDefault();
    view.distance = clamp(view.distance * Math.exp(event.deltaY * 0.001), 0.5, 100);
    requestDraw();
  }, { passive: false });

  new ResizeObserver(requestDraw).observe(canvas);
  window.addEventListener('resize', requestDraw);
  requestDraw();
}

function createProgram(gl, vertexSource, fragmentSource) {
  const vertex = compileShader(gl, gl.VERTEX_SHADER, vertexSource);
  const fragment = compileShader(gl, gl.FRAGMENT_SHADER, fragmentSource);
  if (!vertex || !fragment) return null;
  const program = gl.createProgram();
  gl.attachShader(program, vertex);
  gl.attachShader(program, fragment);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    console.error(gl.getProgramInfoLog(program));
    gl.deleteProgram(program);
    return null;
  }
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);
  return program;
}

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    console.error(gl.getShaderInfoLog(shader));
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

function clamp(value, min, max) { return Math.min(max, Math.max(min, value)); }

function applyUrlState() {
  const params = new URLSearchParams(window.location.search);
  const controls = [
    ['focal', '#focal-length', 18, 135],
    ['apertureWidth', '#aperture-width', 10, 36],
    ['apertureHeight', '#aperture-height', 6, 27],
    ['near', '#clip-near', 0.01, 5],
    ['far', '#clip-far', 0.1, 30],
  ];
  for (const [key, selector, min, max] of controls) {
    if (!params.has(key)) continue;
    const value = Number(params.get(key));
    if (Number.isFinite(value)) {
      document.querySelector(selector).value = String(clamp(value, min, max));
    }
  }
  const near = Number(document.querySelector('#clip-near').value);
  const farInput = document.querySelector('#clip-far');
  if (Number(farInput.value) <= near) farInput.value = String(Math.min(30, near + 0.05));
  const mode = params.get('display');
  if (mode === 'wireframe' || mode === 'solid-wire') {
    document.querySelector('#display-mode').value = mode;
  }
  const model = params.get('model');
  if (model === 'compact' || model === 'nuke' || model === 'cinema') {
    document.querySelector('#camera-model').value = model;
  }
  return {
    yaw: readUrlNumber(params, 'yaw', 0.62, -6.28, 6.28),
    pitch: readUrlNumber(params, 'pitch', 0.48, -1.42, 1.42),
    distance: readUrlNumber(params, 'distance', 10.2, 0.5, 100),
    targetX: readUrlNumber(params, 'targetX', 0, -100, 100),
    targetY: readUrlNumber(params, 'targetY', 0, -100, 100),
    targetZ: readUrlNumber(params, 'targetZ', -5, -100, 100),
  };
}

function readUrlNumber(params, key, fallback, min, max) {
  if (!params.has(key)) return fallback;
  const value = Number(params.get(key));
  return Number.isFinite(value) ? clamp(value, min, max) : fallback;
}

function perspective(out, fov, aspect, near, far) {
  const f = 1 / Math.tan(fov / 2);
  out.fill(0);
  out[0] = f / aspect;
  out[5] = f;
  out[10] = (far + near) / (near - far);
  out[11] = -1;
  out[14] = (2 * far * near) / (near - far);
}

function lookAt(out, eye, center) {
  let zx = eye[0] - center[0];
  let zy = eye[1] - center[1];
  let zz = eye[2] - center[2];
  let length = Math.hypot(zx, zy, zz) || 1;
  zx /= length; zy /= length; zz /= length;
  let xx = zz;
  let xy = 0;
  let xz = -zx;
  length = Math.hypot(xx, xy, xz) || 1;
  xx /= length; xy /= length; xz /= length;
  const yx = zy * xz - zz * xy;
  const yy = zz * xx - zx * xz;
  const yz = zx * xy - zy * xx;
  out[0] = xx; out[1] = yx; out[2] = zx; out[3] = 0;
  out[4] = xy; out[5] = yy; out[6] = zy; out[7] = 0;
  out[8] = xz; out[9] = yz; out[10] = zz; out[11] = 0;
  out[12] = -(xx * eye[0] + xy * eye[1] + xz * eye[2]);
  out[13] = -(yx * eye[0] + yy * eye[1] + yz * eye[2]);
  out[14] = -(zx * eye[0] + zy * eye[1] + zz * eye[2]);
  out[15] = 1;
}

function multiply(out, a, b) {
  for (let column = 0; column < 4; column += 1) {
    for (let row = 0; row < 4; row += 1) {
      out[column * 4 + row] =
        a[row] * b[column * 4] +
        a[4 + row] * b[column * 4 + 1] +
        a[8 + row] * b[column * 4 + 2] +
        a[12 + row] * b[column * 4 + 3];
    }
  }
}
