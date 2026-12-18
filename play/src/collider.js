// High-Performance Zero-GC Spatial-Hash Triangle Collider + Chained Spline Grind Detector + Camera Occlusion
import * as THREE from 'three';

const _v0 = new THREE.Vector3();
const _v1 = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _e1 = new THREE.Vector3();
const _e2 = new THREE.Vector3();
const _n = new THREE.Vector3();
const _p = new THREE.Vector3();
const _t = new THREE.Vector3();
const _q = new THREE.Vector3();
const _orig = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _h = new THREE.Vector3();
const _s = new THREE.Vector3();
const _qvec = new THREE.Vector3();
const _tan1 = new THREE.Vector3();
const _tan2 = new THREE.Vector3();
const _ab = new THREE.Vector3();
const _ac = new THREE.Vector3();
const _ap = new THREE.Vector3();
const _bp = new THREE.Vector3();
const _cp = new THREE.Vector3();
const _cCenter = new THREE.Vector3();
const _cQ = new THREE.Vector3();
const _cDiff = new THREE.Vector3();
const _cPush = new THREE.Vector3();
const _vlMove = new THREE.Vector3();
const _vlDir0 = new THREE.Vector3();
const _vlDir1 = new THREE.Vector3();
const _vlOrig1 = new THREE.Vector3();
const _vlDir2 = new THREE.Vector3();
const _vlOrig2 = new THREE.Vector3();
const _wrOrig = new THREE.Vector3();
const _wrDir = new THREE.Vector3();
const _wrNegN = new THREE.Vector3();
const _wrWallN = new THREE.Vector3();
const _wrProbe = new THREE.Vector3();
const _camDir = new THREE.Vector3();
const _swOrig = new THREE.Vector3();
const _swDir = new THREE.Vector3();

// Pre-allocated constant probe offset tables (zero GC in hot loops)
const GROUND_OFFSETS_X = [0.12, -0.12, 0, 0];
const GROUND_OFFSETS_Z = [0, 0, 0.12, -0.12];
const NORMAL_OFFSETS_STEEP_1 = [0.08, -0.08];
const NORMAL_OFFSETS_STEEP_2 = [0, 0];
const NORMAL_OFFSETS_FLAT_1 = [0.10, -0.10, 0, 0];
const NORMAL_OFFSETS_FLAT_2 = [0, 0, 0.10, -0.10];
const TRANSFER_ANGLES_MOVING = [0, -0.26, 0.26, -0.52, 0.52];
const TRANSFER_ANGLES_VERT = [0, 1.05, -1.05, 2.1, -2.1, Math.PI];
const SPINE_ANGLES = [0, 0.18, -0.18, 0.36, -0.36];
const HIP_DEGS = [28, -28, 44, -44, 62, -62, 82, -82, 100, -100];

const TRI_STRIDE = 15; // [ax,ay,az, bx,by,bz, cx,cy,cz, nx,ny,nz, minY, maxY, matType]

// Exact 3D closest point on triangle (a, b, c) to point p (Ericson RTCD 5.1.5, zero allocations!)
function closestPointOnTri(p, a, b, c, out) {
  _ab.subVectors(b, a);
  _ac.subVectors(c, a);
  _ap.subVectors(p, a);
  const d1 = _ab.dot(_ap);
  const d2 = _ac.dot(_ap);
  if (d1 <= 0 && d2 <= 0) return out.copy(a);

  _bp.subVectors(p, b);
  const d3 = _ab.dot(_bp);
  const d4 = _ac.dot(_bp);
  if (d3 >= 0 && d4 <= d3) return out.copy(b);

  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) {
    const v = d1 / (d1 - d3);
    return out.copy(a).addScaledVector(_ab, v);
  }

  _cp.subVectors(p, c);
  const d5 = _ab.dot(_cp);
  const d6 = _ac.dot(_cp);
  if (d6 >= 0 && d5 <= d6) return out.copy(c);

  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) {
    const w = d2 / (d2 - d6);
    return out.copy(a).addScaledVector(_ac, w);
  }

  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) {
    const w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
    return out.copy(b).addScaledVector(_v2.subVectors(c, b), w);
  }

  const denom = 1 / (va + vb + vc);
  const v = vb * denom;
  const w = vc * denom;
  return out.copy(a).addScaledVector(_ab, v).addScaledVector(_ac, w);
}

export function unityPointToThree(p) {
  return [-p[0], p[1], p[2]];
}

export function unmirrorUnityGltf(_root) {
  // Intentionally no-op: mirrored_x() from Python is already unmirrored in right-handed Three.js.
}

export class SpatialCollider {
  constructor(cellSize = 2.5) {
    this.cellSize = cellSize;
    this.invCell = 1 / cellSize;
    this.triData = new Float32Array(0);
    this.triCount = 0;
    this.cells = new Map();
    this.splines = [];
    this.bounds = { minX: -40, maxX: 40, minZ: -40, maxZ: 40 };

    // Integer stamp buffer replaces all `new Set()` allocations in raycasts/sweeps!
    this._stamps = new Int32Array(0);
    this._stamp = 0;

    // Reusable scratch hit records for zero-GC internal queries
    this._rayHit = { point: new THREE.Vector3(), normal: new THREE.Vector3(), dist: 0, matType: 0 };
    this._ptHit = { y: 0, normal: new THREE.Vector3(), matType: 0 };
    this._ptHitBest = { y: 0, normal: new THREE.Vector3(), matType: 0 };
    this._normalHit = { point: new THREE.Vector3(), y: 0, normal: new THREE.Vector3(), offset: 0, matType: 0 };
    this._wheelHit = { height: 0, normal: new THREE.Vector3(), matType: 0 };
    this._hitNormalOut = new THREE.Vector3();
    this._wallNormalOut = new THREE.Vector3();
    this._connOut = { spline: null, t: 0, sign: 1 };
    this._grindHitOut = { spline: null, t: 0, point: new THREE.Vector3(), sign: 1 };
    this._transferOut = { x: 0, y: 0, z: 0, normal: new THREE.Vector3(), downYaw: 0, dist: 0 };
    this._spineOut = { x: 0, y: 0, z: 0, normal: new THREE.Vector3(), downYaw: 0, dist: 0, kind: '' };
    this._hipOut = { x: 0, y: 0, z: 0, normal: new THREE.Vector3(), downYaw: 0, dist: 0, kind: 'HIP TRANSFER' };
    this._wallCandOut = {
      point: new THREE.Vector3(),
      normal: new THREE.Vector3(),
      wallHorizNormal: new THREE.Vector3(),
      matType: 0,
      yHit: 0,
      tHit: 0,
      distPerp: 0,
      into: 0,
    };
  }

  _nextStamp() {
    let s = ++this._stamp;
    if (s >= 0x7fffffff) {
      this._stamps.fill(0);
      this._stamp = 1;
      s = 1;
    }
    return s;
  }

  buildFromScene(root, splines = [], isIndoor = false) {
    const raw = [];
    this.cells.clear();
    this.splines = [];
    root.updateMatrixWorld(true);

    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    const invCell = this.invCell;
    let triCount = 0;

    root.traverse((obj) => {
      if (!obj.isMesh || !obj.geometry) return;
      if (obj.userData && obj.userData.skipCollider) return;
      const name = (obj.name || '').toLowerCase();
      if (
        name.includes('foampit_cubes') ||
        name.includes('emissive_lamp') ||
        name.includes('truss') ||
        name.includes('ceiling') ||
        name.includes('roof') ||
        name.includes('canopy') ||
        name.includes('foliage') ||
        name.includes('shrub') ||
        name.includes('spruce') ||
        name.includes('poplar') ||
        name.includes('ivy') ||
        name.includes('window_glass') ||
        name.includes('highrise') ||
        name.includes('bldg') ||
        name.includes('house_roof')
      ) {
        return;
      }

      // Surface material hint: 0=concrete/asphalt, 1=wood, 2=grass/gravel, 3=metal
      let matType = 0;
      if (name.includes('wood') || name.includes('birch') || name.includes('plywood') || name.includes('slat')) matType = 1;
      else if (name.includes('grass') || name.includes('gravel') || name.includes('soil') || name.includes('foam')) matType = 2;
      else if (name.includes('metal') || name.includes('coping') || name.includes('rail') || name.includes('flatbar')) matType = 3;

      const geom = obj.geometry;
      const pos = geom.attributes.position;
      if (!pos) return;
      const idx = geom.index;
      const mat = obj.matrixWorld;
      const tc = idx ? idx.count / 3 : pos.count / 3;

      for (let i = 0; i < tc; i++) {
        const i0 = idx ? idx.getX(i * 3) : i * 3;
        const i1 = idx ? idx.getX(i * 3 + 1) : i * 3 + 1;
        const i2 = idx ? idx.getX(i * 3 + 2) : i * 3 + 2;

        _v0.fromBufferAttribute(pos, i0).applyMatrix4(mat);
        _v1.fromBufferAttribute(pos, i1).applyMatrix4(mat);
        _v2.fromBufferAttribute(pos, i2).applyMatrix4(mat);

        _e1.subVectors(_v1, _v0);
        _e2.subVectors(_v2, _v0);
        _n.crossVectors(_e1, _e2);
        const len = _n.length();
        if (len < 1e-6) continue;
        _n.multiplyScalar(1 / len);

        if (_n.y < -0.55) continue;

        const tMinX = Math.min(_v0.x, _v1.x, _v2.x);
        const tMaxX = Math.max(_v0.x, _v1.x, _v2.x);
        const tMinY = Math.min(_v0.y, _v1.y, _v2.y);
        const tMaxY = Math.max(_v0.y, _v1.y, _v2.y);
        const tMinZ = Math.min(_v0.z, _v1.z, _v2.z);
        const tMaxZ = Math.max(_v0.z, _v1.z, _v2.z);

        if (
          name.includes('obst_') ||
          name.includes('pad_') ||
          name.includes('ramp') ||
          name.includes('floor') ||
          name.includes('deck') ||
          name.includes('bowl') ||
          name.includes('quarter') ||
          name.includes('spine')
        ) {
          if (tMinX < minX) minX = tMinX;
          if (tMaxX > maxX) maxX = tMaxX;
          if (tMinZ < minZ) minZ = tMinZ;
          if (tMaxZ > maxZ) maxZ = tMaxZ;
        }

        raw.push(
          _v0.x, _v0.y, _v0.z,
          _v1.x, _v1.y, _v1.z,
          _v2.x, _v2.y, _v2.z,
          _n.x, _n.y, _n.z,
          tMinY, tMaxY, matType
        );
        triCount++;
      }
    });

    // Strip hidden coincident opposite-facing internal partition walls (e.g., prism slice boundaries
    // inside curved transitions and shared internal walls between adjacent jumpbox/deck solids).
    // Preserves 100% of exposed exterior walls (even when adjacent to a shorter obstacle like a spine!).
    const rawCount = triCount;
    const culled = new Uint8Array(rawCount);
    const planeBuckets = new Map();
    const vertMeta = new Array(rawCount);

    for (let i = 0; i < rawCount; i++) {
      const o = i * TRI_STRIDE;
      const nx = raw[o + 9], ny = raw[o + 10], nz = raw[o + 11];
      if (Math.abs(ny) >= 0.25) continue;
      const hLen = Math.hypot(nx, nz);
      if (hLen < 0.70) continue;
      const hnx = nx / hLen, hnz = nz / hLen;
      const sign = Math.abs(hnx) > 1e-4 ? (hnx > 0 ? 1 : -1) : (hnz > 0 ? 1 : -1);
      const cnx = hnx * sign, cnz = hnz * sign;
      const tx = -cnz, tz = cnx;
      const ax = raw[o], ay = raw[o + 1], az = raw[o + 2];
      const bx = raw[o + 3], by = raw[o + 4], bz = raw[o + 5];
      const cx_ = raw[o + 6], cy_ = raw[o + 7], cz_ = raw[o + 8];
      const cd = cnx * ((ax + bx + cx_) / 3) + cnz * ((az + bz + cz_) / 3);
      const u0 = ax * tx + az * tz, u1 = bx * tx + bz * tz, u2 = cx_ * tx + cz_ * tz;
      const meta = {
        i, nx: hnx, nz: hnz, cd,
        u0, y0: ay, u1, y1: by, u2, y2: cy_,
        minU: Math.min(u0, u1, u2), maxU: Math.max(u0, u1, u2),
        minY: raw[o + 12], maxY: raw[o + 13],
      };
      vertMeta[i] = meta;
      const qnx = Math.round(cnx * 20);
      const qnz = Math.round(cnz * 20);
      const qd = Math.round(cd * 100);
      const pKey = `${qnx},${qnz},${qd}`;
      let list = planeBuckets.get(pKey);
      if (!list) { list = []; planeBuckets.set(pKey, list); }
      list.push(meta);
    }

    const ptInTri2D = (pu, py, b) => {
      if (pu < b.minU - 0.015 || pu > b.maxU + 0.015 || py < b.minY - 0.015 || py > b.maxY + 0.015) return false;
      const v0u = b.u2 - b.u0, v0y = b.y2 - b.y0;
      const v1u = b.u1 - b.u0, v1y = b.y1 - b.y0;
      const v2u = pu - b.u0, v2y = py - b.y0;
      const denom = v0u * v1y - v0y * v1u;
      if (Math.abs(denom) < 1e-8) return false;
      const invD = 1 / denom;
      const s = (v2u * v1y - v2y * v1u) * invD;
      if (s < -0.015 || s > 1.015) return false;
      const t = (v0u * v2y - v0y * v2u) * invD;
      return t >= -0.015 && (s + t) <= 1.015;
    };

    for (const [pKey, list] of planeBuckets.entries()) {
      const [qnxS, qnzS, qdS] = pKey.split(',');
      const qd = Number(qdS);
      const neighbors = [];
      for (let dOff = -1; dOff <= 1; dOff++) {
        const nb = planeBuckets.get(`${qnxS},${qnzS},${qd + dOff}`);
        if (nb) {
          for (let k = 0; k < nb.length; k++) neighbors.push(nb[k]);
        }
      }
      if (neighbors.length < 2) continue;

      for (let ai = 0; ai < list.length; ai++) {
        const a = list[ai];
        const cu = (a.u0 + a.u1 + a.u2) / 3;
        const cy = (a.y0 + a.y1 + a.y2) / 3;
        const su0 = a.u0 * 0.88 + cu * 0.12, sy0 = a.y0 * 0.88 + cy * 0.12;
        const su1 = a.u1 * 0.88 + cu * 0.12, sy1 = a.y1 * 0.88 + cy * 0.12;
        const su2 = a.u2 * 0.88 + cu * 0.12, sy2 = a.y2 * 0.88 + cy * 0.12;
        let c0 = false, c1 = false, c2 = false, cc = false;

        for (let bi = 0; bi < neighbors.length; bi++) {
          const b = neighbors[bi];
          if (a.nx * b.nx + a.nz * b.nz > -0.95) continue;
          if (Math.abs(a.cd - b.cd) > 0.012) continue;
          if (!c0 && ptInTri2D(su0, sy0, b)) c0 = true;
          if (!c1 && ptInTri2D(su1, sy1, b)) c1 = true;
          if (!c2 && ptInTri2D(su2, sy2, b)) c2 = true;
          if (!cc && ptInTri2D(cu, cy, b)) cc = true;
          if (c0 && c1 && c2 && cc) {
            culled[a.i] = 1;
            break;
          }
        }
      }
    }

    const kept = [];
    let keptCount = 0;
    for (let i = 0; i < rawCount; i++) {
      if (culled[i]) continue;
      const o = i * TRI_STRIDE;
      const tIdx = keptCount++;
      for (let k = 0; k < TRI_STRIDE; k++) kept.push(raw[o + k]);
      const tMinX = Math.min(raw[o], raw[o + 3], raw[o + 6]);
      const tMaxX = Math.max(raw[o], raw[o + 3], raw[o + 6]);
      const tMinZ = Math.min(raw[o + 2], raw[o + 5], raw[o + 8]);
      const tMaxZ = Math.max(raw[o + 2], raw[o + 5], raw[o + 8]);
      const cx0 = Math.floor(tMinX * invCell);
      const cx1 = Math.floor(tMaxX * invCell);
      const cz0 = Math.floor(tMinZ * invCell);
      const cz1 = Math.floor(tMaxZ * invCell);
      for (let cx = cx0; cx <= cx1; cx++) {
        for (let cz = cz0; cz <= cz1; cz++) {
          const key = (cx + 4096) * 8192 + (cz + 4096);
          let bucket = this.cells.get(key);
          if (!bucket) {
            bucket = [];
            this.cells.set(key, bucket);
          }
          bucket.push(tIdx);
        }
      }
    }

    this.triCount = keptCount;
    this.triData = new Float32Array(kept);
    this._stamps = new Int32Array(keptCount);
    this._stamp = 0;

    // Compact cell buckets into Int32Arrays for cache-friendly hot-loop traversal
    for (const [key, list] of this.cells.entries()) {
      this.cells.set(key, Int32Array.from(list));
    }

    if (Number.isFinite(minX)) {
      const margin = isIndoor ? 1.5 : 18.0;
      this.bounds = { minX: minX - margin, maxX: maxX + margin, minZ: minZ - margin, maxZ: maxZ + margin };
    }

    // Build grind spline segments + precompute endpoint adjacency for seamless curved coping/rail chaining!
    for (const s of splines || []) {
      if (!s.p0 || !s.p1 || s.p0.length < 3 || s.p1.length < 3) continue;
      const a = new THREE.Vector3(-s.p0[0], s.p0[1], s.p0[2]);
      const b = new THREE.Vector3(-s.p1[0], s.p1[1], s.p1[2]);
      const dir = new THREE.Vector3().subVectors(b, a);
      const len = dir.length();
      if (len < 0.25) continue;
      dir.multiplyScalar(1 / len);
      const isMetal = s.type === 'rail' || s.type === 'coping' || s.type === 'angle';
      this.splines.push({
        id: s.id || 'rail',
        type: s.type || 'rail',
        a, b, dir, len,
        isMetal,
        // Surface friction factor: steel rails/coping glide faster than concrete ledges
        baseFriction: isMetal ? 0.52 : 1.05,
        linksA: [],
        linksB: [],
      });
    }

    // Link adjacent splines within 0.34m at endpoints (supports curved bowls & kinked down-rails!)
    const linkR2 = 0.34 * 0.34;
    for (let i = 0; i < this.splines.length; i++) {
      const si = this.splines[i];
      for (let j = i + 1; j < this.splines.length; j++) {
        const sj = this.splines[j];
        if (si.a.distanceToSquared(sj.a) < linkR2) {
          si.linksA.push({ spline: sj, enterAtStart: true });
          sj.linksA.push({ spline: si, enterAtStart: true });
        }
        if (si.a.distanceToSquared(sj.b) < linkR2) {
          si.linksA.push({ spline: sj, enterAtStart: false });
          sj.linksB.push({ spline: si, enterAtStart: true });
        }
        if (si.b.distanceToSquared(sj.a) < linkR2) {
          si.linksB.push({ spline: sj, enterAtStart: true });
          sj.linksA.push({ spline: si, enterAtStart: false });
        }
        if (si.b.distanceToSquared(sj.b) < linkR2) {
          si.linksB.push({ spline: sj, enterAtStart: false });
          sj.linksB.push({ spline: si, enterAtStart: false });
        }
      }
    }
  }

  /**
   * Seamless spline-to-spline transition when reaching either end of a curved bowl coping or kinked rail.
   */
  findConnectedSpline(currentSpline, exitingEndB, travelDir) {
    const links = exitingEndB ? currentSpline.linksB : currentSpline.linksA;
    if (!links || links.length === 0) return null;
    let found = false;
    let bestDot = 0.38; // allow up to ~67 deg bend (curved bowls, kinked rails)
    const out = this._connOut;
    for (let i = 0; i < links.length; i++) {
      const link = links[i];
      const next = link.spline;
      const nextSign = link.enterAtStart ? 1 : -1;
      const d = (next.dir.x * travelDir.x + next.dir.y * travelDir.y + next.dir.z * travelDir.z) * nextSign;
      if (d > bestDot) {
        bestDot = d;
        out.spline = next;
        out.t = link.enterAtStart ? 0.04 : Math.max(0.04, next.len - 0.04);
        out.sign = nextSign;
        found = true;
      }
    }
    return found ? out : null;
  }

  /**
   * Zero-GC single-point downward raycast into reusable `out` object.
   */
  _samplePointInto(x, startY, z, maxDrop, out) {
    const invCell = this.invCell;
    const cx = Math.floor(x * invCell);
    const cz = Math.floor(z * invCell);
    const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
    if (!bucket) return null;

    const td = this.triData;
    let bestY = startY - maxDrop;
    let bestOff = -1;

    for (let i = 0; i < bucket.length; i++) {
      const o = bucket[i] * TRI_STRIDE;
      if (td[o + 10] < 0.06) continue;
      if (td[o + 13] < bestY || td[o + 12] > startY + 0.12) continue;

      const ax = td[o], az = td[o + 2];
      const bx = td[o + 3], bz = td[o + 5];
      const cx_ = td[o + 6], cz_ = td[o + 8];

      const v0x = cx_ - ax, v0z = cz_ - az;
      const v1x = bx - ax, v1z = bz - az;
      const v2x = x - ax, v2z = z - az;
      const denom = v0x * v1z - v0z * v1x;
      if (Math.abs(denom) < 1e-8) continue;
      const invD = 1 / denom;
      const u = (v2x * v1z - v2z * v1x) * invD;
      if (u < -0.002 || u > 1.002) continue;
      const v = (v0x * v2z - v0z * v2x) * invD;
      if (v < -0.002 || u + v > 1.002) continue;

      const y = td[o + 1] + u * (td[o + 7] - td[o + 1]) + v * (td[o + 4] - td[o + 1]);
      if (y <= startY + 0.08 && y > bestY) {
        bestY = y;
        bestOff = o;
      }
    }

    if (bestOff < 0) return null;
    out.y = bestY;
    out.normal.set(td[bestOff + 9], td[bestOff + 10], td[bestOff + 11]);
    out.matType = td[bestOff + 14];
    return out;
  }

  _samplePoint(x, startY, z, maxDrop = 12.0) {
    return this._samplePointInto(x, startY, z, maxDrop, this._ptHit);
  }

  /**
   * Robust 5-point tire-footprint downward ground sample (zero allocations — returns reusable record).
   */
  sampleGround(x, startY, z, maxDrop = 12.0) {
    const out = this._ptHitBest;
    let found = this._samplePointInto(x, startY, z, maxDrop, out) !== null;
    for (let i = 0; i < 4; i++) {
      const h = this._samplePointInto(x + GROUND_OFFSETS_X[i], startY, z + GROUND_OFFSETS_Z[i], maxDrop, this._ptHit);
      if (h && (!found || h.y > out.y + 0.015)) {
        out.y = h.y;
        out.normal.copy(h.normal);
        out.matType = h.matType;
        found = true;
      }
    }
    return found ? out : null;
  }

  /**
   * Zero-GC 3D Moller-Trumbore raycast with Int32Array stamp deduplication.
   */
  _raycast3D(orig, dir, maxDist, refNormal = null, minNormalDot = 0.45, hitBackfaces = false, excludeNormal = null, excludeDot = 0.72, minFrontCos = 0.18) {
    const invCell = this.invCell;
    const endX = orig.x + dir.x * maxDist;
    const endZ = orig.z + dir.z * maxDist;
    const cx0 = Math.floor(Math.min(orig.x, endX) * invCell) - 1;
    const cx1 = Math.floor(Math.max(orig.x, endX) * invCell) + 1;
    const cz0 = Math.floor(Math.min(orig.z, endZ) * invCell) - 1;
    const cz1 = Math.floor(Math.max(orig.z, endZ) * invCell) + 1;

    const minYRay = Math.min(orig.y, orig.y + dir.y * maxDist) - 0.15;
    const maxYRay = Math.max(orig.y, orig.y + dir.y * maxDist) + 0.15;

    const td = this.triData;
    const stamps = this._stamps;
    const stamp = this._nextStamp();

    let bestT = maxDist;
    let bestOff = -1;

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (stamps[id] === stamp) continue;
          stamps[id] = stamp;

          const o = id * TRI_STRIDE;
          const ny = td[o + 10];
          if (!hitBackfaces && ny < -0.08) continue;
          if (td[o + 13] < minYRay || td[o + 12] > maxYRay) continue;

          const nx = td[o + 9], nz = td[o + 11];
          const denomN = dir.x * nx + dir.y * ny + dir.z * nz;
          if (!hitBackfaces && denomN > -minFrontCos) continue;
          if (hitBackfaces && Math.abs(denomN) < 0.08) continue;

          if (refNormal) {
            const ndot = nx * refNormal.x + ny * refNormal.y + nz * refNormal.z;
            if (ndot < minNormalDot) continue;
          }
          if (excludeNormal) {
            const edot = nx * excludeNormal.x + ny * excludeNormal.y + nz * excludeNormal.z;
            if (edot > excludeDot) continue;
          }

          const ax = td[o], ay = td[o + 1], az = td[o + 2];
          _v0.set(ax, ay, az);
          _e1.set(td[o + 3] - ax, td[o + 4] - ay, td[o + 5] - az);
          _e2.set(td[o + 6] - ax, td[o + 7] - ay, td[o + 8] - az);

          _h.crossVectors(dir, _e2);
          const a = _e1.dot(_h);
          if (Math.abs(a) < 1e-7) continue;
          const f = 1 / a;
          _s.subVectors(orig, _v0);
          const u = f * _s.dot(_h);
          if (u < -0.015 || u > 1.015) continue;
          _qvec.crossVectors(_s, _e1);
          const v = f * dir.dot(_qvec);
          if (v < -0.015 || u + v > 1.015) continue;

          const t = f * _e2.dot(_qvec);
          if (t >= 0.02 && t < bestT) {
            bestT = t;
            bestOff = o;
          }
        }
      }
    }

    if (bestOff < 0) return null;
    const hit = this._rayHit;
    hit.point.set(orig.x + dir.x * bestT, orig.y + dir.y * bestT, orig.z + dir.z * bestT);
    hit.normal.set(td[bestOff + 9], td[bestOff + 10], td[bestOff + 11]);
    hit.dist = bestT;
    hit.matType = td[bestOff + 14];
    return hit;
  }

  /**
   * Zero-GC swept 3D segment anti-tunneling probe from `fromPos` to `toPos`.
   * Catches fast drops AND rising/diagonal hits into sloped ramps, decks, or walls so a rider can never clip inside an obstacle.
   */
  sweepSegment(fromPos, toPos, excludeNormal = null, excludeDot = 0.72) {
    _swDir.subVectors(toPos, fromPos);
    const len = _swDir.length();
    if (len < 1e-4) return null;
    _swDir.multiplyScalar(1 / len);
    const padBack = 0.05;
    _swOrig.copy(fromPos).addScaledVector(_swDir, -padBack);
    const hit = this._raycast3D(_swOrig, _swDir, len + padBack + 0.06, null, -1, false, excludeNormal, excludeDot, 0.008);
    if (!hit) return null;
    if (hit.dist < padBack - 0.03) return null;
    return hit;
  }

  /**
   * Zero-GC camera wall-occlusion raycast from `from` (rider head/pivot) to `to` (desired cam).
   * Returns safe distance along `from -> to` pulled forward by `margin` if occluded, or full distance if clear.
   */
  raycastCamera(from, to, margin = 0.28, minDist = 0.65) {
    _camDir.subVectors(to, from);
    const fullDist = _camDir.length();
    if (fullDist < minDist) return fullDist;
    _camDir.multiplyScalar(1 / fullDist);
    const hit = this._raycast3D(from, _camDir, fullDist, null, -1, true);
    if (!hit) return fullDist;
    return Math.max(minDist, hit.dist - margin);
  }

  /**
   * Surface-normal ground/transition probe for smooth 0..90 deg vert & concave ramp riding (zero allocations).
   */
  sampleAlongNormal(pos, currentNormal, maxDrop = 1.45, startOffset = 0.62, moveDir = null) {
    _dir.copy(currentNormal).normalize().negate();
    _orig.copy(pos).addScaledVector(currentNormal, startOffset);
    const totalDist = startOffset + maxDrop;

    if (Math.abs(currentNormal.y) < 0.9) {
      _tan1.set(0, 1, 0).cross(currentNormal).normalize();
    } else {
      _tan1.set(1, 0, 0).cross(currentNormal).normalize();
    }
    _tan2.crossVectors(currentNormal, _tan1).normalize();

    let bestDist = Infinity;
    let bestMat = 0;
    let found = false;
    const out = this._normalHit;
    let nSumX = 0, nSumY = 0, nSumZ = 0, nCount = 0;

    // Smooth curvature continuity: a curved transition never jumps >58 deg in a single 1/120s step!
    // Raising minDot from 0.22 -> 0.52 on transitions prevents internal vertical wood ribs (ny=0) from hijacking a 45 deg ramp!
    const minDot = currentNormal.y < 0.92 ? 0.52 : 0.35;
    const h0 = this._raycast3D(_orig, _dir, totalDist, currentNormal, minDot);
    if (h0) {
      bestDist = h0.dist;
      out.normal.copy(h0.normal);
      bestMat = h0.matType;
      found = true;
      nSumX += h0.normal.x * 2;
      nSumY += h0.normal.y * 2;
      nSumZ += h0.normal.z * 2;
      nCount += 2;
    }

    const isSteep = currentNormal.y < 0.78;
    const o1 = isSteep ? NORMAL_OFFSETS_STEEP_1 : NORMAL_OFFSETS_FLAT_1;
    const o2 = isSteep ? NORMAL_OFFSETS_STEEP_2 : NORMAL_OFFSETS_FLAT_2;
    for (let i = 0; i < o1.length; i++) {
      _p.copy(_orig).addScaledVector(_tan1, o1[i]).addScaledVector(_tan2, o2[i]);
      const h = this._raycast3D(_p, _dir, totalDist, currentNormal, minDot);
      if (h) {
        if (!found || h.dist < bestDist - 0.01) {
          bestDist = h.dist;
          out.normal.copy(h.normal);
          bestMat = h.matType;
          found = true;
        }
        if (Math.abs(h.dist - bestDist) < 0.14 && h.normal.dot(out.normal) > 0.70) {
          nSumX += h.normal.x;
          nSumY += h.normal.y;
          nSumZ += h.normal.z;
          nCount += 1;
        }
      }
    }

    // Forward concave-transition anticipation:
    //   - NEVER teleport out.point forward along moveDir (that would act as an artificial escalator up transitions!).
    //   - Instead, gently anticipate the upcoming concave normal on flat->transition entry (only blend normal, keep exact wheel point!),
    //     or serve as a close-range seam fallback ONLY if the primary normal rays missed (!found).
    if (moveDir && moveDir.lengthSq() > 0.25) {
      _vlDir0.copy(_dir).addScaledVector(moveDir, 0.45).normalize();
      _vlOrig1.copy(pos).addScaledVector(currentNormal, Math.min(0.42, startOffset + 0.10));
      const hFwd = this._raycast3D(_vlOrig1, _vlDir0, startOffset + 0.55, currentNormal, 0.20);
      if (hFwd && hFwd.normal.y >= 0.08 && hFwd.normal.dot(moveDir) < -0.06) {
        const dyCurve = hFwd.point.y - pos.y;
        const distCurve = hFwd.point.distanceTo(pos);
        if (dyCurve > -0.08 && dyCurve < 0.22 && distCurve < 0.28) {
          if (!found) {
            out.point.copy(hFwd.point);
            out.normal.copy(hFwd.normal);
            out.y = hFwd.point.y;
            out.offset = 0;
            out.matType = hFwd.matType;
            return out;
          } else if (currentNormal.y > 0.90 && hFwd.normal.y < out.normal.y - 0.04) {
            // Smoothly tilt normal into the approaching transition curve without shifting pos forward!
            nSumX += hFwd.normal.x * 1.4;
            nSumY += hFwd.normal.y * 1.4;
            nSumZ += hFwd.normal.z * 1.4;
            nCount += 1.4;
          }
        }
      }
    }

    if (!found) return null;
    if (nCount > 0) {
      const invLen = 1 / Math.max(1e-6, Math.hypot(nSumX, nSumY, nSumZ));
      out.normal.set(nSumX * invLen, nSumY * invLen, nSumZ * invLen);
    }
    const offset = bestDist - startOffset;
    out.point.copy(pos).addScaledVector(currentNormal, -offset);
    out.y = out.point.y;
    out.offset = offset;
    out.matType = bestMat;
    return out;
  }

  /**
   * Fast zero-GC single-ray normal probe for independent front & rear wheel/truck ground contact.
   */
  sampleWheelContact(wheelPos, normal, maxDrop = 0.55, startOffset = 0.36) {
    _dir.copy(normal).normalize().negate();
    _orig.copy(wheelPos).addScaledVector(normal, startOffset);
    const h = this._raycast3D(_orig, _dir, startOffset + maxDrop, normal, 0.32);
    if (!h) return null;
    const out = this._wheelHit;
    out.height = startOffset - h.dist;
    out.normal.copy(h.normal);
    out.matType = h.matType;
    return out;
  }

  _testVertRay(o, d, maxD, pos, vel, bestDist, best, refNormal = null, minNormalDot = -1) {
    const h = this._raycast3D(o, d, maxD, refNormal, minNormalDot);
    if (!h) return bestDist;
    if (h.normal.y > 0.85) return bestDist;
    if (vel.dot(h.normal) > 1.8) return bestDist;
    const distPos = h.point.distanceTo(pos);
    if (distPos < bestDist) {
      best.point.copy(h.point);
      best.normal.copy(h.normal);
      best.matType = h.matType;
      best.offset = distPos;
      return distPos;
    }
    return bestDist;
  }

  /**
   * Zero-GC airborne re-entry detector onto steep quarterpipes, bowls & 90 deg vert walls.
   */
  findVertLanding(pos, prevPos, vel, preferNormal = null) {
    let bestDist = 0.78;
    const initDist = bestDist;
    const best = this._normalHit;

    _vlMove.subVectors(pos, prevPos);
    const moveLen = _vlMove.length();
    if (moveLen > 1e-4) {
      _vlDir0.copy(_vlMove).multiplyScalar(1 / moveLen);
      bestDist = this._testVertRay(prevPos, _vlDir0, moveLen + 0.58, pos, vel, bestDist, best);
    }
    if (preferNormal && preferNormal.y < 0.88) {
      _vlDir1.copy(preferNormal).negate().normalize();
      _vlOrig1.copy(pos).addScaledVector(preferNormal, 0.52);
      bestDist = this._testVertRay(_vlOrig1, _vlDir1, 1.45, pos, vel, bestDist, best, preferNormal, 0.25);
    }
    const hSpd = Math.hypot(vel.x, vel.z);
    if (hSpd > 0.5) {
      _vlDir2.set((vel.x / hSpd) * 0.70, -0.71, (vel.z / hSpd) * 0.70).normalize();
      _vlOrig2.copy(pos).addScaledVector(_vlDir2, -0.40);
      bestDist = this._testVertRay(_vlOrig2, _vlDir2, 1.15, pos, vel, bestDist, best);
    }

    return bestDist < initDist ? best : null;
  }

  _sweepWheelSphere(pos, groundNormal, R, minSlopeBlockCos, onlySteepWallTris) {
    // Compute spatial grid bounds directly around _cCenter (fixes steep-vert body sphere spatial cell miss!)
    const invCell = this.invCell;
    const searchR = R + 0.12;
    const cx0 = Math.floor((_cCenter.x - searchR) * invCell);
    const cx1 = Math.floor((_cCenter.x + searchR) * invCell);
    const cz0 = Math.floor((_cCenter.z - searchR) * invCell);
    const cz1 = Math.floor((_cCenter.z + searchR) * invCell);
    const minY = _cCenter.y - R - 0.05;
    const maxY = _cCenter.y + R + 0.05;
    const R2 = R * R;
    const td = this.triData;
    const stamps = this._stamps;
    const stamp = this._nextStamp();
    let hit = false;

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (stamps[id] === stamp) continue;
          stamps[id] = stamp;

          const o = id * TRI_STRIDE;
          if (td[o + 13] < minY || td[o + 12] > maxY) continue;

          const nx = td[o + 9], ny = td[o + 10], nz = td[o + 11];
          const triDotG = nx * groundNormal.x + ny * groundNormal.y + nz * groundNormal.z;
          if (triDotG >= minSlopeBlockCos) continue;
          // NEVER let curved rideable ramp / quarterpipe faces act as brick walls!
          if (!onlySteepWallTris && ny >= 0.14) continue;
          if (onlySteepWallTris && Math.abs(ny) > 0.06) continue;

          _v0.set(td[o], td[o + 1], td[o + 2]);
          _v1.set(td[o + 3], td[o + 4], td[o + 5]);
          _v2.set(td[o + 6], td[o + 7], td[o + 8]);
          closestPointOnTri(_cCenter, _v0, _v1, _v2, _cQ);

          _cDiff.subVectors(_cCenter, _cQ);
          const d2 = _cDiff.lengthSq();
          if (d2 >= R2 || d2 < 1e-10) continue;

          const dist = Math.sqrt(d2);
          _cDiff.multiplyScalar(1 / dist);

          if (_cDiff.x * nx + _cDiff.y * ny + _cDiff.z * nz < 0.05) continue;

          const climbCos = _cDiff.dot(groundNormal);
          if (climbCos >= minSlopeBlockCos) continue;

          const pen = R - dist;
          _cPush.copy(_cDiff).addScaledVector(groundNormal, -climbCos);
          const pLen = _cPush.length();
          if (pLen > 1e-5) {
            _cPush.multiplyScalar(1 / pLen);
            pos.addScaledVector(_cPush, pen);
            _cCenter.addScaledVector(_cPush, pen);
            this._hitNormalOut.copy(_cPush);
            hit = true;
          }
        }
      }
    }
    return hit;
  }

  /**
   * Zero-GC wheel-curvature & torso sphere collision using Int32Array stamp deduplication.
   * Curved transitions/quarterpipes/bowls are never falsely treated as brick walls!
   */
  resolveWheelCollision(pos, groundNormal, wheelRadius = 0.257, includeBodySphere = true) {
    _cCenter.copy(pos).addScaledVector(groundNormal, wheelRadius);
    let hit = this._sweepWheelSphere(pos, groundNormal, wheelRadius, 0.18, false);

    // Skip upper body sphere on curved transitions (prevents torso from slamming into upper vert of the ramp you're entering!)
    if (includeBodySphere && groundNormal.y >= 0.95) {
      _cCenter.copy(pos).addScaledVector(groundNormal, 0.95);
      if (this._sweepWheelSphere(pos, groundNormal, 0.24, 0.12, true)) hit = true;
    }

    return hit ? this._hitNormalOut : null;
  }

  _resolveWallSphere(pos, centerY, radius, ignoreNormal) {
    _cCenter.set(pos.x, centerY, pos.z);
    const invCell = this.invCell;
    const cx0 = Math.floor((pos.x - radius) * invCell);
    const cx1 = Math.floor((pos.x + radius) * invCell);
    const cz0 = Math.floor((pos.z - radius) * invCell);
    const cz1 = Math.floor((pos.z + radius) * invCell);
    const minY = _cCenter.y - radius - 0.05;
    const maxY = _cCenter.y + radius + 0.05;
    const R2 = radius * radius;

    const td = this.triData;
    const stamps = this._stamps;
    const stamp = this._nextStamp();
    let hit = false;

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (stamps[id] === stamp) continue;
          stamps[id] = stamp;

          const o = id * TRI_STRIDE;
          if (td[o + 13] < minY || td[o + 12] > maxY) continue;
          const nx = td[o + 9], ny = td[o + 10], nz = td[o + 11];
          if (Math.abs(ny) > 0.24) continue;
          if (ignoreNormal) {
            if (nx * ignoreNormal.x + ny * ignoreNormal.y + nz * ignoreNormal.z > 0.45) continue;
          }
          _v0.set(td[o], td[o + 1], td[o + 2]);
          _v1.set(td[o + 3], td[o + 4], td[o + 5]);
          _v2.set(td[o + 6], td[o + 7], td[o + 8]);
          closestPointOnTri(_cCenter, _v0, _v1, _v2, _cQ);
          _cDiff.subVectors(_cCenter, _cQ);
          const d2 = _cDiff.lengthSq();
          if (d2 >= R2 || d2 < 1e-10) continue;
          const dist = Math.sqrt(d2);
          _cDiff.multiplyScalar(1 / dist);
          if (_cDiff.x * nx + _cDiff.y * ny + _cDiff.z * nz < 0.05) continue;
          const pen = radius - dist;
          pos.x += _cDiff.x * pen;
          pos.z += _cDiff.z * pen;
          _cCenter.x += _cDiff.x * pen;
          _cCenter.z += _cDiff.z * pen;
          this._wallNormalOut.set(_cDiff.x, 0, _cDiff.z).normalize();
          hit = true;
        }
      }
    }
    return hit;
  }

  /**
   * Zero-GC mid-air dual-sphere (lower wheel + upper body) 3D collision against walls.
   * Prevents wheels from clipping horizontally underneath a jumpbox/deck edge while torso is above it!
   */
  resolveWalls(pos, radius = 0.36, _onTransition = false, ignoreNormal = null) {
    const lowR = Math.min(radius, 0.28);
    const hitLow = this._resolveWallSphere(pos, pos.y + 0.24, lowR, ignoreNormal);
    const hitHigh = this._resolveWallSphere(pos, pos.y + 0.62, radius, ignoreNormal);
    return (hitLow || hitHigh) ? this._wallNormalOut : null;
  }

  /**
   * Find nearest grind spline within `snapDist` when airborne & approaching a rail/coping/ledge.
   */
  findNearestGrind(pos, vel, snapDist = 0.52) {
    let found = false;
    let bestD2 = snapDist * snapDist;
    const out = this._grindHitOut;
    for (let i = 0; i < this.splines.length; i++) {
      const s = this.splines[i];
      _t.subVectors(pos, s.a);
      const proj = _t.dot(s.dir);
      if (proj < -0.15 || proj > s.len + 0.15) continue;
      const clamped = Math.max(0.05, Math.min(s.len - 0.05, proj));
      _q.copy(s.a).addScaledVector(s.dir, clamped);
      const dy = pos.y - _q.y;
      if (dy < -0.22 || dy > 0.55) continue;
      const dx = pos.x - _q.x;
      const dz = pos.z - _q.z;
      const d2 = dx * dx + dy * dy * 1.4 + dz * dz;
      if (d2 < bestD2) {
        const speedAlong = vel.x * s.dir.x + vel.y * s.dir.y + vel.z * s.dir.z;
        bestD2 = d2;
        out.spline = s;
        out.t = clamped;
        out.point.copy(_q);
        out.sign = speedAlong >= 0 ? 1 : -1;
        found = true;
      }
    }
    return found ? out : null;
  }

  distToNearestCoping(pos) {
    let bestD2 = Infinity;
    for (let i = 0; i < this.splines.length; i++) {
      const s = this.splines[i];
      if (s.type !== 'coping') continue;
      _t.subVectors(pos, s.a);
      const proj = Math.max(0, Math.min(s.len, _t.dot(s.dir)));
      _q.copy(s.a).addScaledVector(s.dir, proj);
      const d2 = pos.distanceToSquared(_q);
      if (d2 < bestD2) bestD2 = d2;
    }
    return bestD2 < Infinity ? Math.sqrt(bestD2) : Infinity;
  }

  /**
   * Fast single-point transfer landing probe (10x faster than legacy 5-point scan).
   */
  findTransferLanding(pos, vel, yaw = 0) {
    const hSpd = Math.hypot(vel.x, vel.z);
    const hasHoriz = hSpd >= 1.1;
    const baseDx = hasHoriz ? vel.x / hSpd : Math.sin(yaw);
    const baseDz = hasHoriz ? vel.z / hSpd : Math.cos(yaw);

    let found = false;
    let bestScore = Infinity;
    const out = this._transferOut;

    const angles = hasHoriz ? TRANSFER_ANGLES_MOVING : TRANSFER_ANGLES_VERT;
    const maxDist = hasHoriz ? Math.min(6.4, Math.max(2.6, hSpd * 0.72 + 1.4)) : 2.3;
    const step = hasHoriz ? 1.25 : 0.90;

    for (let ai = 0; ai < angles.length; ai++) {
      const ang = angles[ai];
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = baseDx * ca - baseDz * sa;
      const dz = baseDx * sa + baseDz * ca;

      for (let dist = 0.95; dist <= maxDist; dist += step) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this._samplePointInto(sx, pos.y + 1.2, sz, 6.2, this._ptHit);
        if (!hit) continue;
        if (hit.normal.y > 0.24 && hit.normal.y < 0.93) {
          const hLen = Math.hypot(hit.normal.x, hit.normal.z);
          if (hLen < 0.15) continue;
          const nx = hit.normal.x / hLen;
          const nz = hit.normal.z / hLen;
          const align = nx * baseDx + nz * baseDz;
          if (hasHoriz && align < 0.28) continue;
          const score = dist * 0.55 + Math.abs(ang) * 2.4 - align * 1.6;
          if (score < bestScore) {
            bestScore = score;
            out.x = sx;
            out.y = hit.y;
            out.z = sz;
            out.normal.copy(hit.normal);
            out.downYaw = Math.atan2(nx, nz);
            out.dist = dist;
            found = true;
          }
        }
      }
    }
    return found ? out : null;
  }

  /**
   * Fast Spine, Boxjump & Hip Transfer detector (uses single-point probes — zero takeoff hitch).
   */
  findSpineOrHipTransfer(pos, approachDir, takeoffNormal, steerInput = 0) {
    let ax = approachDir ? approachDir.x : 0;
    let az = approachDir ? approachDir.z : 0;
    let aLen = Math.hypot(ax, az);
    const tnx = takeoffNormal ? takeoffNormal.x : 0;
    const tnz = takeoffNormal ? takeoffNormal.z : 0;
    const tnLen = Math.hypot(tnx, tnz);

    if (aLen < 0.25 && tnLen > 0.15) {
      ax = -tnx / tnLen;
      az = -tnz / tnLen;
      aLen = 1;
    } else if (aLen >= 0.25) {
      ax /= aLen;
      az /= aLen;
      if (tnLen > 0.25 && (ax * (-tnx / tnLen) + az * (-tnz / tnLen)) > 0.45) {
        ax = ax * 0.72 + (-tnx / tnLen) * 0.28;
        az = az * 0.72 + (-tnz / tnLen) * 0.28;
        const l2 = Math.hypot(ax, az);
        if (l2 > 1e-4) { ax /= l2; az /= l2; }
      }
    } else {
      return null;
    }

    const tny = takeoffNormal ? takeoffNormal.y : 1;

    let foundSpine = false;
    let bestSpineScore = Infinity;
    const spineOut = this._spineOut;
    for (let ai = 0; ai < SPINE_ANGLES.length; ai++) {
      const ang = SPINE_ANGLES[ai];
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = ax * ca + az * sa;
      const dz = -ax * sa + az * ca;

      for (let dist = 0.75; dist <= 5.2; dist += 0.65) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this._samplePointInto(sx, pos.y + 0.55, sz, 4.4, this._ptHit);
        if (!hit) continue;
        if (hit.normal.y < 0.16 || hit.normal.y > 0.92) continue;
        if (hit.normal.x * tnx + hit.normal.y * tny + hit.normal.z * tnz > 0.72) continue;

        const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
        if (nhLen < 0.18) continue;
        const nhx = hit.normal.x / nhLen;
        const nhz = hit.normal.z / nhLen;
        const align = nhx * dx + nhz * dz;
        if (align < 0.38) continue;

        const drop = pos.y - hit.y;
        if (drop < -0.35 || drop > 4.0) continue;

        const score = dist * 0.38 + Math.abs(drop - 0.85) * 0.85 + Math.abs(hit.normal.y - 0.58) * 1.4 + Math.abs(ang) * 1.6 - align * 1.5;
        if (score < bestSpineScore) {
          bestSpineScore = score;
          spineOut.x = sx;
          spineOut.y = hit.y;
          spineOut.z = sz;
          spineOut.normal.copy(hit.normal);
          spineOut.downYaw = Math.atan2(nhx, nhz);
          spineOut.dist = dist;
          spineOut.kind = dist <= 2.7 ? 'SPINE TRANSFER' : 'TRANSFER';
          foundSpine = true;
        }
      }
    }
    if (foundSpine && Math.abs(steerInput) < 0.62) return spineOut;

    let foundHip = false;
    let bestHipScore = Infinity;
    const hipOut = this._hipOut;
    for (let ai = 0; ai < HIP_DEGS.length; ai++) {
      const deg = HIP_DEGS[ai];
      const ang = THREE.MathUtils.degToRad(deg);
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = ax * ca + az * sa;
      const dz = -ax * sa + az * ca;

      const sideSign = -Math.sign(ang);
      const steerMatch = steerInput * sideSign;
      if (Math.abs(deg) > 72 && steerMatch < 0.18) continue;
      if (Math.abs(steerInput) > 0.35 && steerMatch < -0.15) continue;

      for (let dist = 1.2; dist <= 6.0; dist += 0.75) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this._samplePointInto(sx, pos.y + 0.65, sz, 4.5, this._ptHit);
        if (!hit) continue;
        if (hit.normal.y < 0.16 || hit.normal.y > 0.91) continue;
        if (hit.normal.x * tnx + hit.normal.y * tny + hit.normal.z * tnz > 0.84) continue;

        const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
        if (nhLen < 0.18) continue;
        const nhx = hit.normal.x / nhLen;
        const nhz = hit.normal.z / nhLen;
        const align = nhx * dx + nhz * dz;
        if (align < 0.10) continue;

        const drop = pos.y - hit.y;
        if (drop < -0.45 || drop > 4.2) continue;

        const score = dist * 0.48 + Math.abs(drop - 0.85) * 0.8 + Math.abs(ang) * 0.75 - align * 1.4 - steerMatch * 2.2;
        if (score < bestHipScore) {
          bestHipScore = score;
          hipOut.x = sx;
          hipOut.y = hit.y;
          hipOut.z = sz;
          hipOut.normal.copy(hit.normal);
          hipOut.downYaw = Math.atan2(nhx, nhz);
          hipOut.dist = dist;
          hipOut.kind = 'HIP TRANSFER';
          foundHip = true;
        }
      }
    }
    return foundHip ? hipOut : (foundSpine ? spineOut : null);
  }

  /**
   * Zero-GC ballistic Wallride detector.
   */
  findWallrideCandidate(pos, vel, gravity = 19.0, maxDist = 2.6) {
    const hSpd = Math.hypot(vel.x, vel.z);
    if (hSpd < 2.0) return null;

    const hDirX = vel.x / hSpd;
    const hDirZ = vel.z / hSpd;
    _wrDir.set(hDirX, 0, hDirZ);
    _wrOrig.set(pos.x, pos.y + 0.32, pos.z);

    const hit = this._raycast3D(_wrOrig, _wrDir, maxDist, null, -1);
    if (!hit) return null;
    if (Math.abs(hit.normal.y) > 0.28) return null;

    const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
    if (nhLen < 0.70) return null;
    const nhx = hit.normal.x / nhLen;
    const nhz = hit.normal.z / nhLen;

    const into = -(hDirX * nhx + hDirZ * nhz);
    if (into < 0.68) return null;

    const tHit = hit.dist / hSpd;
    if (tHit > 0.44) return null;

    const hitX = hit.point.x, hitZ = hit.point.z;
    const yHit = pos.y + vel.y * tHit - 0.5 * gravity * tHit * tHit;
    const floorHit = this._samplePointInto(hitX + nhx * 0.45, Math.max(pos.y, yHit) + 0.5, hitZ + nhz * 0.45, 8.0, this._ptHit);
    const floorY = floorHit ? floorHit.y : 0;
    if (yHit < floorY + 0.18) return null;

    _wrWallN.set(nhx, 0, nhz);
    _wrNegN.set(-nhx, 0, -nhz);
    _wrProbe.set(hitX + nhx * 0.58, yHit, hitZ + nhz * 0.58);
    const hitMid = this._raycast3D(_wrProbe, _wrNegN, 0.90, _wrWallN, 0.75);
    if (!hitMid) return null;

    const midPtX = hitMid.point.x, midPtY = hitMid.point.y, midPtZ = hitMid.point.z;
    const midNx = hitMid.normal.x, midNy = hitMid.normal.y, midNz = hitMid.normal.z;
    const midMat = hitMid.matType;

    _wrProbe.set(hitX + nhx * 0.58, yHit + 0.34, hitZ + nhz * 0.58);
    const hitAbove = this._raycast3D(_wrProbe, _wrNegN, 0.90, _wrWallN, 0.75);
    if (!hitAbove) return null;

    const yApex = pos.y + (vel.y > 0 ? (vel.y * vel.y) / (2 * gravity) : 0);
    const deckBehind = this._samplePointInto(hitX - nhx * 0.32, Math.max(yApex, yHit) + 0.45, hitZ - nhz * 0.32, 1.4, this._ptHit);
    if (deckBehind && deckBehind.normal.y > 0.80 && deckBehind.y > floorY + 0.22 && yApex >= deckBehind.y + 0.06 && yHit >= deckBehind.y - 0.26) {
      return null;
    }

    const distPerp = Math.max(0, (pos.x - midPtX) * nhx + (pos.z - midPtZ) * nhz);
    const out = this._wallCandOut;
    out.point.set(midPtX, midPtY, midPtZ);
    out.normal.set(midNx, midNy, midNz).normalize();
    out.wallHorizNormal.set(nhx, 0, nhz);
    out.matType = midMat;
    out.yHit = yHit;
    out.tHit = tHit;
    out.distPerp = distPerp;
    out.into = into;
    return out;
  }
}
