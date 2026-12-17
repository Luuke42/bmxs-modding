// Fast 2D Spatial-Hash Triangle Collider + Spline Grind Detector + Unity-X Un-Mirroring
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

/**
 * Note on Unity-mirrored GLBs in Right-Handed Three.js (+Z = North, +Y = Up, -X = East/Right, +X = West/Left):
 * Our Python generators export GLBs with `mirrored_x()`, which ALREADY matches Three.js right-handed world orientation
 * without mirroring any park! We only mirror Unity-coordinate JSONs (grind_splines, spawn_point, foliage) via X -> -X.
 */
export function unityPointToThree(p) {
  return [-p[0], p[1], p[2]];
}

// Kept as a no-op export for backwards compatibility
export function unmirrorUnityGltf(_root) {
  // Intentionally do NOT mirror GLBs: mirrored_x() from Python is already unmirrored in right-handed Three.js!
}

export class SpatialCollider {
  constructor(cellSize = 2.5) {
    this.cellSize = cellSize;
    this.tris = []; // Float32Array chunks: [ax,ay,az, bx,by,bz, cx,cy,cz, nx,ny,nz, minY, maxY, matType]
    this.cells = new Map();
    this.splines = [];
    this.bounds = { minX: -40, maxX: 40, minZ: -40, maxZ: 40 };
  }

  buildFromScene(root, splines = [], isIndoor = false) {
    this.tris = [];
    this.cells.clear();
    this.splines = [];
    root.updateMatrixWorld(true);

    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    const invCell = 1 / this.cellSize;

    root.traverse((obj) => {
      if (!obj.isMesh || !obj.geometry) return;
      if (obj.userData && obj.userData.skipCollider) return;
      const name = (obj.name || '').toLowerCase();
      // Skip non-colliding foliage, foampit visual cubes, lamps, ceilings, roofs, trees, distant buildings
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

      // Surface material hint for audio & friction: 0=concrete/asphalt, 1=wood, 2=grass/gravel, 3=metal
      let matType = 0;
      if (name.includes('wood') || name.includes('birch') || name.includes('plywood') || name.includes('slat')) matType = 1;
      else if (name.includes('grass') || name.includes('gravel') || name.includes('soil') || name.includes('foam')) matType = 2;
      else if (name.includes('metal') || name.includes('coping') || name.includes('rail') || name.includes('flatbar')) matType = 3;

      const geom = obj.geometry;
      const pos = geom.attributes.position;
      if (!pos) return;
      const idx = geom.index;
      const mat = obj.matrixWorld;
      const triCount = idx ? idx.count / 3 : pos.count / 3;

      for (let i = 0; i < triCount; i++) {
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

        // Skip downward-facing underside faces of slabs (not needed for riding or wall bumps)
        if (_n.y < -0.55) continue;

        const tIdx = this.tris.length;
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

        this.tris.push([
          _v0.x, _v0.y, _v0.z,
          _v1.x, _v1.y, _v1.z,
          _v2.x, _v2.y, _v2.z,
          _n.x, _n.y, _n.z,
          tMinY, tMaxY, matType,
        ]);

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
    });

    if (Number.isFinite(minX)) {
      const margin = isIndoor ? 1.5 : 18.0;
      this.bounds = { minX: minX - margin, maxX: maxX + margin, minZ: minZ - margin, maxZ: maxZ + margin };
    }

    // Precompute grind spline segments (negate X from Unity-coord JSON so splines match Three.js unmirrored GLB 1:1!)
    for (const s of splines || []) {
      if (!s.p0 || !s.p1 || s.p0.length < 3 || s.p1.length < 3) continue;
      const a = new THREE.Vector3(-s.p0[0], s.p0[1], s.p0[2]);
      const b = new THREE.Vector3(-s.p1[0], s.p1[1], s.p1[2]);
      const dir = new THREE.Vector3().subVectors(b, a);
      const len = dir.length();
      if (len < 0.25) continue;
      dir.multiplyScalar(1 / len);
      this.splines.push({
        id: s.id || 'rail',
        type: s.type || 'rail',
        a, b, dir, len,
        isMetal: s.type === 'rail' || s.type === 'coping' || s.type === 'angle',
      });
    }
  }

  /**
   * Single-point downward raycast finding highest rideable surface (normal.y >= 0.06) below startY.
   */
  _samplePoint(x, startY, z, maxDrop = 12.0) {
    const invCell = 1 / this.cellSize;
    const cx = Math.floor(x * invCell);
    const cz = Math.floor(z * invCell);
    const key = (cx + 4096) * 8192 + (cz + 4096);
    const bucket = this.cells.get(key);
    if (!bucket) return null;

    let bestY = startY - maxDrop;
    let bestTri = null;

    for (let i = 0; i < bucket.length; i++) {
      const tr = this.tris[bucket[i]];
      // Allow steep quarterpipe transitions right up to ~86 deg coping lip!
      if (tr[10] < 0.06) continue;
      if (tr[13] < bestY || tr[12] > startY + 0.12) continue;

      const ax = tr[0], az = tr[2];
      const bx = tr[3], bz = tr[5];
      const cx_ = tr[6], cz_ = tr[8];

      // Generous barycentric seam tolerance (-0.015) so wheels NEVER slip through triangle seams or board planks!
      const v0x = cx_ - ax, v0z = cz_ - az;
      const v1x = bx - ax, v1z = bz - az;
      const v2x = x - ax, v2z = z - az;
      const denom = v0x * v1z - v0z * v1x;
      if (Math.abs(denom) < 1e-8) continue;
      const invD = 1 / denom;
      const u = (v2x * v1z - v2z * v1x) * invD;
      if (u < -0.015 || u > 1.015) continue;
      const v = (v0x * v2z - v0z * v2x) * invD;
      if (v < -0.015 || u + v > 1.015) continue;

      const y = tr[1] + u * (tr[7] - tr[1]) + v * (tr[4] - tr[1]);
      if (y <= startY + 0.08 && y > bestY) {
        bestY = y;
        bestTri = tr;
      }
    }

    if (!bestTri) return null;
    return {
      y: bestY,
      normal: new THREE.Vector3(bestTri[9], bestTri[10], bestTri[11]),
      matType: bestTri[14],
    };
  }

  /**
   * Robust tire-footprint downward ground sample (center + 4 wheel-patch points +-0.12 m)
   * so riders NEVER fall through ramp seams, plateau plank gaps, or thin deck steps!
   */
  sampleGround(x, startY, z, maxDrop = 12.0) {
    let best = this._samplePoint(x, startY, z, maxDrop);
    // Also probe 4 points around tire patch and take the highest valid surface (prevents falling through seams/edges!)
    const offsets = [[0.12, 0], [-0.12, 0], [0, 0.12], [0, -0.12]];
    for (let i = 0; i < 4; i++) {
      const h = this._samplePoint(x + offsets[i][0], startY, z + offsets[i][1], maxDrop);
      if (h && (!best || h.y > best.y + 0.015)) {
        best = h;
      }
    }
    return best;
  }

  /**
   * Horizontal wall collision sweep at (x, y, z) with sphere radius `r` against near-vertical walls.
   * When riding a steep transition (`onTransition = true`), ignores ramp transition curves so you ride cleanly to the lip!
   */
  resolveWalls(pos, radius = 0.42, onTransition = false) {
    const invCell = 1 / this.cellSize;
    const cx0 = Math.floor((pos.x - radius) * invCell);
    const cx1 = Math.floor((pos.x + radius) * invCell);
    const cz0 = Math.floor((pos.z - radius) * invCell);
    const cz1 = Math.floor((pos.z + radius) * invCell);
    const seen = new Set();
    let hitNormal = null;
    const wallNyCap = onTransition ? 0.06 : 0.20;

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (seen.has(id)) continue;
          seen.add(id);
          const tr = this.tris[id];
          if (Math.abs(tr[10]) > wallNyCap) continue; // Only true vertical walls, never curved quarterpipe faces!
          // Check down to pos.y + 0.08 so low steps & plateau edges also block horizontal tunneling!
          if (pos.y + 0.08 > tr[13] || pos.y + 1.35 < tr[12]) continue;

          // Closest point on triangle to sphere center (pos.x, pos.y + 0.65, pos.z)
          _v0.set(tr[0], tr[1], tr[2]);
          _v1.set(tr[3], tr[4], tr[5]);
          _v2.set(tr[6], tr[7], tr[8]);
          _p.set(pos.x, pos.y + 0.65, pos.z);
          _n.set(tr[9], tr[10], tr[11]);

          const distPlane = _t.subVectors(_p, _v0).dot(_n);
          if (distPlane < -0.15 || distPlane > radius) continue;

          // Project point onto plane & test triangle containment (approx via bounding box + plane)
          _q.copy(_p).addScaledVector(_n, -distPlane);
          const minX = Math.min(tr[0], tr[3], tr[6]) - radius * 0.5;
          const maxX = Math.max(tr[0], tr[3], tr[6]) + radius * 0.5;
          const minZ = Math.min(tr[2], tr[5], tr[8]) - radius * 0.5;
          const maxZ = Math.max(tr[2], tr[5], tr[8]) + radius * 0.5;
          if (_q.x < minX || _q.x > maxX || _q.z < minZ || _q.z > maxZ) continue;
          if (_q.y < tr[12] - 0.1 || _q.y > tr[13] + 0.1) continue;

          const push = radius - distPlane;
          if (push > 0) {
            pos.x += _n.x * push;
            pos.z += _n.z * push;
            hitNormal = _n.clone();
          }
        }
      }
    }
    return hitNormal;
  }

  /**
   * Find nearest grind spline within `snapDist` when airborne & descending onto a rail/coping/ledge.
   */
  findNearestGrind(pos, vel, snapDist = 0.52) {
    let best = null;
    let bestD2 = snapDist * snapDist;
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
        // Require at least some horizontal speed or proximity
        const speedAlong = vel.x * s.dir.x + vel.z * s.dir.z;
        bestD2 = d2;
        best = { spline: s, t: clamped, point: _q.clone(), sign: speedAlong >= 0 ? 1 : -1 };
      }
    }
    return best;
  }

  /**
   * Returns 3D distance from `pos` to the nearest coping spline (type === 'coping'), or Infinity if none.
   * Used to distinguish early quarterpipe pop (Flyout onto deck) vs. late pop near coping (Quarterpipe Air)!
   */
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
   * Scans a realistic fan (+-32 deg) ahead of an airborne rider (or nearby during vertical quarterpipe airs)
   * for a matching sloped transition landing face (spine backside, hip quarter, box landing, quarterpipe return).
   * Returns { x, y, z, normal, downYaw, dist } only when within natural jump reach.
   */
  findTransferLanding(pos, vel, yaw = 0) {
    const hSpd = Math.hypot(vel.x, vel.z);
    const hasHoriz = hSpd >= 1.1;
    const baseDx = hasHoriz ? vel.x / hSpd : Math.sin(yaw);
    const baseDz = hasHoriz ? vel.z / hSpd : Math.cos(yaw);

    let best = null;
    let bestScore = Infinity;

    // 5-ray realistic cone (+-32 deg) for moving jumps, or tight radius around quarterpipe apex when near-vertical
    const angles = hasHoriz ? [0, -0.26, 0.26, -0.54, 0.54] : [0, 1.05, -1.05, 2.1, -2.1, Math.PI];
    const maxDist = hasHoriz ? Math.min(6.4, Math.max(2.6, hSpd * 0.72 + 1.4)) : 2.3;
    const step = hasHoriz ? 0.95 : 0.75;

    for (let ai = 0; ai < angles.length; ai++) {
      const ang = angles[ai];
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = baseDx * ca - baseDz * sa;
      const dz = baseDx * sa + baseDz * ca;

      for (let dist = 0.85; dist <= maxDist; dist += step) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this.sampleGround(sx, pos.y + 1.2, sz, 6.2);
        if (!hit) continue;
        // Sloped transition landing face (neither flat ground nor vertical wall)
        if (hit.normal.y > 0.24 && hit.normal.y < 0.93) {
          const hLen = Math.hypot(hit.normal.x, hit.normal.z);
          if (hLen < 0.15) continue;
          const nx = hit.normal.x / hLen;
          const nz = hit.normal.z / hLen;
          const align = nx * baseDx + nz * baseDz;
          // Require landing slope to face broadly along our travel direction (or any slope under a vertical quarter air)
          if (hasHoriz && align < 0.28) continue;
          const anglePenalty = Math.abs(ang) * 2.4;
          const score = dist * 0.55 + anglePenalty - align * 1.6;
          if (score < bestScore) {
            bestScore = score;
            best = {
              x: sx,
              y: hit.y,
              z: sz,
              normal: hit.normal,
              downYaw: Math.atan2(nx, nz),
              dist,
            };
          }
        }
      }
    }
    return best;
  }
}
