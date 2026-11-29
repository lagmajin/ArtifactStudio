const FLOATS_PER_VERTEX = 7;

const COLOR = {
  body: [0.91, 0.72, 0.40, 1.0],
  near: [0.43, 0.82, 0.88, 0.96],
  far: [0.42, 0.56, 0.65, 0.76],
  side: [0.43, 0.86, 0.66, 0.92],
  fill: [0.22, 0.68, 0.50, 0.10],
  fillFar: [0.26, 0.54, 0.56, 0.16],
  bodyFill: [0.58, 0.39, 0.20, 0.20],
  grid: [0.36, 0.40, 0.45, 0.20],
  gridMajor: [0.46, 0.49, 0.53, 0.30],
  axisX: [0.85, 0.36, 0.36, 0.90],
  axisY: [0.46, 0.78, 0.48, 0.90],
  axisZ: [0.38, 0.59, 0.90, 0.90],
};

const CAMERA_MODELS = {
  compact: {
    body: { backWidth: 0.17, backHeight: 0.12, frontWidth: 0.14, frontHeight: 0.10, backZ: 0.34, frontZ: 0.12 },
    lensRings: [[0.075, 0.055, 0.10], [0.063, 0.047, 0.05], [0.052, 0.040, 0.0]],
    detailBoxes: [],
  },
  nuke: {
    shell: [
      [0.20, 0.14, 0.43], [0.24, 0.17, 0.37],
      [0.24, 0.17, 0.23], [0.17, 0.12, 0.16],
    ].map(([x, y, z]) => [
      [-x * 0.68, -y, z], [x * 0.68, -y, z],
      [x, -y * 0.62, z], [x, y * 0.62, z],
      [x * 0.68, y, z], [-x * 0.68, y, z],
      [-x, y * 0.62, z], [-x, -y * 0.62, z],
    ]),
    lensRings: [[0.10, 0.10, 0.16], [0.10, 0.10, 0.09], [0.13, 0.13, 0.07], [0.13, 0.13, 0.015], [0.10, 0.10, 0.0]],
    detailBoxes: [],
  },
  cinema: {
    body: { backWidth: 0.28, backHeight: 0.19, frontWidth: 0.24, frontHeight: 0.16, backZ: 0.44, frontZ: 0.18 },
    lensRings: [[0.14, 0.105, 0.14], [0.125, 0.094, 0.08], [0.108, 0.082, 0.015]],
    detailBoxes: [
      { minX: -0.19, maxX: 0.19, minY: 0.22, maxY: 0.29, frontZ: 0.12, backZ: 0.37 },
      { minX: -0.13, maxX: -0.025, minY: 0.16, maxY: 0.24, frontZ: 0.43, backZ: 0.57 },
      { minX: -0.22, maxX: 0.22, minY: -0.235, maxY: -0.19, frontZ: 0.13, backZ: 0.39 },
      { minX: -0.18, maxX: 0.18, minY: -0.13, maxY: 0.13, frontZ: -0.045, backZ: 0.02 },
    ],
  },
};
const BOX_EDGES = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [4, 5], [5, 6], [6, 7], [7, 4],
  [0, 4], [1, 5], [2, 6], [3, 7],
];
const BOX_FACES = [
  [0, 1, 2, 3], [4, 7, 6, 5],
  [0, 4, 5, 1], [1, 5, 6, 2],
  [2, 6, 7, 3], [3, 7, 4, 0],
];
const CORNERS_TO_OCTAGON = [5, 7, 1, 3];
const FRUSTUM_ORIGIN = [0, 0, 0];

function vertex(out, offset, x, y, z, color) {
  out[offset] = x;
  out[offset + 1] = y;
  out[offset + 2] = z;
  out[offset + 3] = color[0];
  out[offset + 4] = color[1];
  out[offset + 5] = color[2];
  out[offset + 6] = color[3];
  return offset + FLOATS_PER_VERTEX;
}

function segment(out, offset, a, b, color) {
  offset = vertex(out, offset, a[0], a[1], a[2], color);
  return vertex(out, offset, b[0], b[1], b[2], color);
}

function segmentFromCorners(out, offset, corners, a, b, color) {
  const ai = a * 3;
  const bi = b * 3;
  offset = vertex(out, offset, corners[ai], corners[ai + 1], corners[ai + 2], color);
  return vertex(out, offset, corners[bi], corners[bi + 1], corners[bi + 2], color);
}

function segmentToCorner(out, offset, point, corners, corner, color) {
  const index = corner * 3;
  offset = vertex(out, offset, point[0], point[1], point[2], color);
  return vertex(out, offset, corners[index], corners[index + 1], corners[index + 2], color);
}

function triangleFromCorners(out, offset, corners, a, b, c, color) {
  offset = segmentVertex(out, offset, corners, a, color);
  offset = segmentVertex(out, offset, corners, b, color);
  return segmentVertex(out, offset, corners, c, color);
}

function segmentVertex(out, offset, corners, index, color) {
  const i = index * 3;
  return vertex(out, offset, corners[i], corners[i + 1], corners[i + 2], color);
}

function writeQuadTriangles(out, offset, corners, a, b, c, d, color) {
  offset = triangleFromCorners(out, offset, corners, a, b, c, color);
  return triangleFromCorners(out, offset, corners, a, c, d, color);
}

function writeQuadFill(out, offset, points, color) {
  offset = vertex(out, offset, points[0][0], points[0][1], points[0][2], color);
  offset = vertex(out, offset, points[1][0], points[1][1], points[1][2], color);
  offset = vertex(out, offset, points[2][0], points[2][1], points[2][2], color);
  offset = vertex(out, offset, points[0][0], points[0][1], points[0][2], color);
  offset = vertex(out, offset, points[2][0], points[2][1], points[2][2], color);
  return vertex(out, offset, points[3][0], points[3][1], points[3][2], color);
}

function rectangle(halfWidth, halfHeight, z) {
  return [
    [-halfWidth, -halfHeight, z], [halfWidth, -halfHeight, z],
    [halfWidth, halfHeight, z], [-halfWidth, halfHeight, z],
  ];
}

function boxCorners(box) {
  return [
    [box.minX, box.minY, box.backZ], [box.maxX, box.minY, box.backZ],
    [box.maxX, box.maxY, box.backZ], [box.minX, box.maxY, box.backZ],
    [box.minX, box.minY, box.frontZ], [box.maxX, box.minY, box.frontZ],
    [box.maxX, box.maxY, box.frontZ], [box.minX, box.maxY, box.frontZ],
  ];
}

function appendBoxLines(out, offset, box, color) {
  const corners = boxCorners(box);
  for (const [a, b] of BOX_EDGES)
    offset = segment(out, offset, corners[a], corners[b], color);
  return offset;
}

function appendBoxFills(out, offset, box, color) {
  const corners = boxCorners(box);
  for (const face of BOX_FACES)
    offset = writeQuadFill(out, offset, [
      corners[face[0]], corners[face[1]], corners[face[2]], corners[face[3]],
    ], color);
  return offset;
}

function appendCameraBodyLines(out, offset, model) {
  if (model.shell) {
    for (const [layer, ring] of model.shell.entries()) {
      for (const [i, point] of ring.entries()) {
        offset = segment(out, offset, point, ring[(i + 1) % ring.length], COLOR.body);
        if (layer > 0)
          offset = segment(out, offset, point, model.shell[layer - 1][i], COLOR.body);
      }
    }
    // This raised chevron marks camera up from either end.
    const stripe = [0.51, 0.9, 0.92, 1];
    offset = segment(out, offset, [-0.105, 0.173, 0.34], [0, 0.173, 0.25], stripe);
    offset = segment(out, offset, [0, 0.173, 0.25], [0.105, 0.173, 0.34], stripe);
    return appendLensLines(out, offset, model.lensRings, 4);
  }
  const body = model.body;
  const back = rectangle(body.backWidth, body.backHeight, body.backZ);
  const front = rectangle(body.frontWidth, body.frontHeight, body.frontZ);
  for (let i = 0; i < 4; i += 1) {
    const next = (i + 1) % 4;
    offset = segment(out, offset, back[i], back[next], COLOR.body);
    offset = segment(out, offset, front[i], front[next], COLOR.body);
    offset = segment(out, offset, back[i], front[i], COLOR.body);
  }

  const firstRing = model.lensRings[0];
  for (let i = 0; i < 4; i += 1) {
    const ringPoint = CORNERS_TO_OCTAGON[i];
    const angle = ringPoint * Math.PI / 4;
    offset = segment(out, offset, front[i], [
      Math.cos(angle) * firstRing[0],
      Math.sin(angle) * firstRing[1],
      firstRing[2],
    ], COLOR.body);
  }

  offset = appendLensLines(out, offset, model.lensRings, 1);
  for (const box of model.detailBoxes)
    offset = appendBoxLines(out, offset, box, COLOR.body);
  return offset;
}

function appendLensLines(out, offset, rings, railStep) {
  let previousRing = null;
  for (const [radiusX, radiusY, z] of rings) {
    const ring = new Array(8);
    for (let i = 0; i < 8; i += 1) {
      const angle = i * Math.PI / 4;
      ring[i] = [Math.cos(angle) * radiusX, Math.sin(angle) * radiusY, z];
    }
    for (let i = 0; i < 8; i += 1)
      offset = segment(out, offset, ring[i], ring[(i + 1) % 8], COLOR.body);
    if (previousRing) {
      for (let i = 0; i < 8; i += railStep)
        offset = segment(out, offset, previousRing[i], ring[i], COLOR.body);
    }
    previousRing = ring;
  }

  return offset;
}

function appendCameraBodyFills(out, offset, model) {
  if (model.shell) {
    const shades = [
      [0.24, 0.19, 0.14, 0.70], [0.42, 0.30, 0.17, 0.63],
      [0.56, 0.40, 0.23, 0.63], [0.71, 0.55, 0.33, 0.65],
    ];
    for (let layer = 1; layer < model.shell.length; layer += 1) {
      const back = model.shell[layer - 1];
      const front = model.shell[layer];
      for (let i = 0; i < back.length; i += 1) {
        const next = (i + 1) % back.length;
        offset = writeQuadFill(out, offset, [back[i], back[next], front[next], front[i]],
          shades[Math.min(i, 7 - i)]);
      }
    }
    for (const ring of [model.shell[0], model.shell.at(-1)]) {
      for (let i = 1; i < ring.length - 1; i += 1) {
        for (const [x, y, z] of [ring[0], ring[i], ring[i + 1]])
          offset = vertex(out, offset, x, y, z, shades[0]);
      }
    }
    return offset;
  }
  const body = model.body;
  const back = rectangle(body.backWidth, body.backHeight, body.backZ);
  const front = rectangle(body.frontWidth, body.frontHeight, body.frontZ);
  offset = writeQuadFill(out, offset, back, COLOR.bodyFill);
  offset = writeQuadFill(out, offset, front, COLOR.bodyFill);
  for (let i = 0; i < 4; i += 1)
    offset = writeQuadFill(out, offset, [
      back[i], back[(i + 1) % 4], front[(i + 1) % 4], front[i],
    ], COLOR.bodyFill);
  for (const box of model.detailBoxes)
    offset = appendBoxFills(out, offset, box, COLOR.bodyFill);
  return offset;
}

export function createGeometryBuffers() {
  return {
    corners: new Float32Array(8 * 3),
    lines: new Float32Array(384 * FLOATS_PER_VERTEX),
    fills: new Float32Array(256 * FLOATS_PER_VERTEX),
    lineCount: 0,
    fillCount: 0,
  };
}

export function rebuildFrustumGeometry(buffers, camera) {
  const lens = Math.max(0.001, camera.focalLength);
  const apertureWidth = Math.max(0.001, camera.apertureWidth);
  const apertureHeight = Math.max(0.001, camera.apertureHeight);
  const near = Math.max(0.001, camera.near);
  const far = Math.max(near + 0.01, camera.far);
  const model = CAMERA_MODELS[camera.model] || CAMERA_MODELS.nuke;
  const corners = buffers.corners;

  for (let plane = 0; plane < 2; plane += 1) {
    const distance = plane === 0 ? near : far;
    const halfWidth = distance * apertureWidth / (2 * lens);
    const halfHeight = distance * apertureHeight / (2 * lens);
    const base = plane * 12;
    corners[base] = -halfWidth;
    corners[base + 1] = -halfHeight;
    corners[base + 2] = -distance;
    corners[base + 3] = halfWidth;
    corners[base + 4] = -halfHeight;
    corners[base + 5] = -distance;
    corners[base + 6] = halfWidth;
    corners[base + 7] = halfHeight;
    corners[base + 8] = -distance;
    corners[base + 9] = -halfWidth;
    corners[base + 10] = halfHeight;
    corners[base + 11] = -distance;
  }

  let lineOffset = 0;
  for (let i = 0; i < 4; i += 1) {
    const next = (i + 1) % 4;
    lineOffset = segmentFromCorners(buffers.lines, lineOffset, corners, i, next, COLOR.near);
    lineOffset = segmentFromCorners(buffers.lines, lineOffset, corners, i + 4, next + 4, COLOR.far);
    lineOffset = segmentFromCorners(buffers.lines, lineOffset, corners, i, i + 4, COLOR.side);
    lineOffset = segmentToCorner(buffers.lines, lineOffset, FRUSTUM_ORIGIN, corners, i, COLOR.side);
  }

  lineOffset = appendCameraBodyLines(buffers.lines, lineOffset, model);
  buffers.lineCount = lineOffset / FLOATS_PER_VERTEX;

  let fillOffset = 0;
  for (let i = 0; i < 4; i += 1) {
    const next = (i + 1) % 4;
    fillOffset = writeQuadTriangles(buffers.fills, fillOffset, corners, i, next, next + 4, i + 4, COLOR.fill);
  }
  fillOffset = writeQuadTriangles(buffers.fills, fillOffset, corners, 4, 5, 6, 7, COLOR.fillFar);
  fillOffset = appendCameraBodyFills(buffers.fills, fillOffset, model);
  buffers.fillCount = fillOffset / FLOATS_PER_VERTEX;
}

export function createSceneLines() {
  const data = new Float32Array(100 * FLOATS_PER_VERTEX);
  let offset = 0;
  for (let i = -10; i <= 10; i += 1) {
    const color = i % 5 === 0 ? COLOR.gridMajor : COLOR.grid;
    offset = segment(data, offset, [i, -1.2, -10], [i, -1.2, 10], color);
    offset = segment(data, offset, [-10, -1.2, i], [10, -1.2, i], color);
  }
  offset = segment(data, offset, [0, 0, 0], [1.5, 0, 0], COLOR.axisX);
  offset = segment(data, offset, [0, 0, 0], [0, 1.5, 0], COLOR.axisY);
  offset = segment(data, offset, [0, 0, 0], [0, 0, -1.5], COLOR.axisZ);
  return { data, count: offset / FLOATS_PER_VERTEX };
}
