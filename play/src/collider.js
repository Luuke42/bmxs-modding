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
   * True 3D Moller-Trumbore raycast against spatial-hash triangles along any 3D direction `dir` (unit vector).
   * Supports 0..90 deg vert transitions seamlessly (triN.y >= -0.08) with seam-safe barycentric margin.
   */
  _raycast3D(orig, dir, maxDist, refNormal = null, minNormalDot = 0.45) {
    const invCell = 1 / this.cellSize;
    const endX = orig.x + dir.x * maxDist;
    const endZ = orig.z + dir.z * maxDist;
    const cx0 = Math.floor(Math.min(orig.x, endX) * invCell) - 1;
    const cx1 = Math.floor(Math.max(orig.x, endX) * invCell) + 1;
    const cz0 = Math.floor(Math.min(orig.z, endZ) * invCell) - 1;
    const cz1 = Math.floor(Math.max(orig.z, endZ) * invCell) + 1;

    const minYRay = Math.min(orig.y, orig.y + dir.y * maxDist) - 0.15;
    const maxYRay = Math.max(orig.y, orig.y + dir.y * maxDist) + 0.15;

    let bestT = maxDist;
    let bestTri = null;
    const seen = new Set();

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (seen.has(id)) continue;
          seen.add(id);
          const tr = this.tris[id];
          // Reject upside-down ceilings, but ALLOW full 90 deg vertical vert walls (tr[10] == 0.0)!
          if (tr[10] < -0.08) continue;
          if (tr[13] < minYRay || tr[12] > maxYRay) continue;

          // Only hit front face (ray pointing into surface normal)
          const denomN = dir.x * tr[9] + dir.y * tr[10] + dir.z * tr[11];
          if (denomN > -0.18) continue;

          if (refNormal) {
            const ndot = tr[9] * refNormal.x + tr[10] * refNormal.y + tr[11] * refNormal.z;
            if (ndot < minNormalDot) continue;
          }

          _v0.set(tr[0], tr[1], tr[2]);
          _e1.set(tr[3] - tr[0], tr[4] - tr[1], tr[5] - tr[2]);
          _e2.set(tr[6] - tr[0], tr[7] - tr[1], tr[8] - tr[2]);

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
            bestTri = tr;
          }
        }
      }
    }

    if (!bestTri) return null;
    return {
      point: new THREE.Vector3(orig.x + dir.x * bestT, orig.y + dir.y * bestT, orig.z + dir.z * bestT),
      normal: new THREE.Vector3(bestTri[9], bestTri[10], bestTri[11]),
      dist: bestT,
      matType: bestTri[14],
    };
  }

  /**
   * Surface-normal ground/transition probe for smooth 0..90 deg vert riding!
   * Casts along -currentNormal from slightly above the surface so 85-90 deg vert walls track seamlessly.
   */
  sampleAlongNormal(pos, currentNormal, maxDrop = 1.45, startOffset = 0.62) {
    _dir.copy(currentNormal).normalize().negate();
    _orig.copy(pos).addScaledVector(currentNormal, startOffset);
    const totalDist = startOffset + maxDrop;

    // Build lateral axis perpendicular to currentNormal & Y (sideways along ramp width ONLY -- NEVER behind the rider along -Y!)
    if (Math.abs(currentNormal.y) < 0.9) {
      _tan1.set(0, 1, 0).cross(currentNormal).normalize();
    } else {
      _tan1.set(1, 0, 0).cross(currentNormal).normalize();
    }
    _tan2.crossVectors(currentNormal, _tan1).normalize();

    let best = this._raycast3D(_orig, _dir, totalDist, currentNormal, 0.42);
    // On steep transitions/verts (ny < 0.75), only probe sideways (+-0.08 m along coping) so we NEVER snag behind the lip!
    const offsets = currentNormal.y < 0.75
      ? [[0.08, 0], [-0.08, 0]]
      : [[0.10, 0], [-0.10, 0], [0, 0.10], [0, -0.10]];
    for (let i = 0; i < offsets.length; i++) {
      _p.copy(_orig).addScaledVector(_tan1, offsets[i][0]).addScaledVector(_tan2, offsets[i][1]);
      const h = this._raycast3D(_p, _dir, totalDist, currentNormal, 0.42);
      if (h && (!best || h.dist < best.dist - 0.01)) {
        best = h;
      }
    }
    if (!best) return null;
    // Project contact cleanly along currentNormal (never drag rider backward onto an offset ray!)
    const offset = best.dist - startOffset;
    const contactPt = new THREE.Vector3().copy(pos).addScaledVector(currentNormal, -offset);
    return {
      point: contactPt,
      y: contactPt.y,
      normal: best.normal,
      offset,
      matType: best.matType,
    };
  }

  /**
   * Fast single-ray normal probe for independent front & rear wheel/truck ground contact.
   * Returns signed surface height relative to `wheelPos` along `normal` (+ above, - below), or null.
   */
  sampleWheelContact(wheelPos, normal, maxDrop = 0.55, startOffset = 0.36) {
    _dir.copy(normal).normalize().negate();
    _orig.copy(wheelPos).addScaledVector(normal, startOffset);
    const h = this._raycast3D(_orig, _dir, startOffset + maxDrop, normal, 0.32);
    if (!h) return null;
    return {
      height: startOffset - h.dist, // > 0 means surface is higher than wheelPos along normal
      normal: h.normal,
      matType: h.matType,
    };
  }

  /**
   * Detects airborne re-entry onto steep quarterpipes & 90 deg vert walls when descending!
   * Checks a downward+outward fan against ramp faces so falling back into a vert wall re-attaches cleanly
   * instead of bouncing off it as a solid wall.
   */
  findVertLanding(pos, prevPos, vel, preferNormal = null) {
    const dirs = [];
    // 1. Direct motion sweep prevPos -> pos
    const move = new THREE.Vector3().subVectors(pos, prevPos);
    const moveLen = move.length();
    if (moveLen > 1e-4) {
      dirs.push({ o: prevPos, d: move.clone().multiplyScalar(1 / moveLen), max: moveLen + 0.48 });
    }
    // 2. Along remembered vert normal (dropping straight back down a 90 deg vert wall!)
    if (preferNormal && preferNormal.y < 0.72) {
      const d = preferNormal.clone().negate().normalize();
      const o = pos.clone().addScaledVector(preferNormal, 0.45);
      dirs.push({ o, d, max: 1.25 });
    }
    // 3. Downward-angled probe along horizontal velocity (for transfers into steep banks/quarters)
    const hSpd = Math.hypot(vel.x, vel.z);
    if (hSpd > 0.6) {
      const d = new THREE.Vector3(vel.x / hSpd * 0.75, -0.66, vel.z / hSpd * 0.75).normalize();
      const o = pos.clone().addScaledVector(d, -0.35);
      dirs.push({ o, d, max: 0.95 });
    }

    let best = null;
    for (let i = 0; i < dirs.length; i++) {
      const h = this._raycast3D(dirs[i].o, dirs[i].d, dirs[i].max, null, -1);
      if (!h) continue;
      // Only attach to curved/steep transition faces (including 90 deg vert!), skip flat floors handled by sampleGround
      if (h.normal.y > 0.92) continue;
      // Make sure we are approaching or moving along the transition face (not flying upward away from it)
      if (vel.dot(h.normal) > 1.8) continue;
      // Verify it's actually near the rider (within 0.62 m of current pos so steep vert re-entry catches smoothly!)
      const distPos = h.point.distanceTo(pos);
      if (distPos < 0.62 && (!best || distPos < best.distPos)) {
        best = { point: h.point, normal: h.normal, matType: h.matType, distPos };
      }
    }
    return best;
  }

  /**
   * True wheel-curvature physics collision using exact 3D closest-point-on-triangle sphere contact!
   * - Wheel sphere sits at `pos + groundNormal * wheelRadius` (BMX: R=0.257 m 20" wheel, Skate: R=0.055 m wheel).
   * - Contact points on the LOWER arc of the wheel (`contactN . groundNormal >= 0.42`, i.e. < 65 deg)
   *   are smoothly rollable (transitions, banks, quarterpipes, bowls, wobbels, tiny BMX-rollable lips).
   * - Contact points near/above axle height (`contactN . groundNormal < 0.42`, e.g. 50 cm curbs, walls, ledges)
   *   physically push the wheel back along the riding plane and block forward motion!
   * - A secondary torso sphere (`pos + groundNormal * 0.95`, R=0.26 m) prevents clipping into tall hall walls.
   */
  resolveWheelCollision(pos, groundNormal, wheelRadius = 0.257, includeBodySphere = true) {
    const invCell = 1 / this.cellSize;
    const searchR = Math.max(wheelRadius, 0.32) + 0.10;
    const cx0 = Math.floor((pos.x - searchR) * invCell);
    const cx1 = Math.floor((pos.x + searchR) * invCell);
    const cz0 = Math.floor((pos.z - searchR) * invCell);
    const cz1 = Math.floor((pos.z + searchR) * invCell);

    let hitNormal = null;
    const seen = new Set();

    // Helper: test a true 3D sphere centered at `_cCenter` with radius `R`
    const sweepSphere = (R, minSlopeBlockCos, onlySteepWallTris) => {
      const minY = _cCenter.y - R - 0.05;
      const maxY = _cCenter.y + R + 0.05;
      seen.clear();
      for (let cx = cx0; cx <= cx1; cx++) {
        for (let cz = cz0; cz <= cz1; cz++) {
          const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
          if (!bucket) continue;
          for (let i = 0; i < bucket.length; i++) {
            const id = bucket[i];
            if (seen.has(id)) continue;
            seen.add(id);
            const tr = this.tris[id];
            if (tr[13] < minY || tr[12] > maxY) continue;

            // Skip triangles whose face normal is aligned with the surface we're riding (smooth ramps/transitions!)
            const triDotG = tr[9] * groundNormal.x + tr[10] * groundNormal.y + tr[11] * groundNormal.z;
            if (triDotG >= minSlopeBlockCos) continue;
            if (onlySteepWallTris && Math.abs(tr[10]) > 0.22) continue;

            _v0.set(tr[0], tr[1], tr[2]);
            _v1.set(tr[3], tr[4], tr[5]);
            _v2.set(tr[6], tr[7], tr[8]);
            closestPointOnTri(_cCenter, _v0, _v1, _v2, _cQ);

            _cDiff.subVectors(_cCenter, _cQ);
            const d2 = _cDiff.lengthSq();
            if (d2 >= R * R || d2 < 1e-10) continue;

            const dist = Math.sqrt(d2);
            _cDiff.multiplyScalar(1 / dist); // True radial contact normal from contact point Q -> wheel center!

            // Ignore backside contacts (triangle facing away from contact)
            const faceAlign = _cDiff.x * tr[9] + _cDiff.y * tr[10] + _cDiff.z * tr[11];
            if (faceAlign < 0.05) continue;

            // Pure wheel-curvature climb criterion:
            // If contact lies on the lower rollable arc of the circular wheel (dot >= minSlopeBlockCos),
            // the wheel rolls smoothly UP over it instead of blocking!
            const climbCos = _cDiff.dot(groundNormal);
            if (climbCos >= minSlopeBlockCos) continue;

            // Contact is near/above axle height -> push wheel back purely tangent to groundNormal (NEVER lift onto curb!)
            const pen = R - dist;
            _cPush.copy(_cDiff).addScaledVector(groundNormal, -climbCos);
            const pLen = _cPush.length();
            if (pLen > 1e-5) {
              _cPush.multiplyScalar(1 / pLen);
              pos.addScaledVector(_cPush, pen);
              _cCenter.addScaledVector(_cPush, pen);
              hitNormal = _cPush.clone();
            }
          }
        }
      }
    };

    // 1. Real circular wheel sphere at `pos + groundNormal * wheelRadius` (BMX R=0.257m, Skate R=0.055m)
    _cCenter.copy(pos).addScaledVector(groundNormal, wheelRadius);
    sweepSphere(wheelRadius, 0.42, false);

    // 2. Rider torso sphere at `pos + groundNormal * 0.95` against true vertical walls only
    if (includeBodySphere) {
      _cCenter.copy(pos).addScaledVector(groundNormal, 0.95);
      sweepSphere(0.26, 0.30, true);
    }

    return hitNormal;
  }

  /**
   * Mid-air exact 3D sphere collision against walls (exempts remembered vert launch wall).
   */
  resolveWalls(pos, radius = 0.36, _onTransition = false, ignoreNormal = null) {
    const refN = ignoreNormal || _v0.set(0, 1, 0);
    _cCenter.set(pos.x, pos.y + 0.55, pos.z);
    const invCell = 1 / this.cellSize;
    const cx0 = Math.floor((pos.x - radius) * invCell);
    const cx1 = Math.floor((pos.x + radius) * invCell);
    const cz0 = Math.floor((pos.z - radius) * invCell);
    const cz1 = Math.floor((pos.z + radius) * invCell);
    const minY = _cCenter.y - radius - 0.05;
    const maxY = _cCenter.y + radius + 0.05;
    const seen = new Set();
    let hitNormal = null;

    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const bucket = this.cells.get((cx + 4096) * 8192 + (cz + 4096));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const id = bucket[i];
          if (seen.has(id)) continue;
          seen.add(id);
          const tr = this.tris[id];
          if (tr[13] < minY || tr[12] > maxY) continue;
          if (Math.abs(tr[10]) > 0.18) continue;
          if (ignoreNormal) {
            const ndot = tr[9] * ignoreNormal.x + tr[10] * ignoreNormal.y + tr[11] * ignoreNormal.z;
            if (ndot > 0.45) continue;
          }
          _v0.set(tr[0], tr[1], tr[2]);
          _v1.set(tr[3], tr[4], tr[5]);
          _v2.set(tr[6], tr[7], tr[8]);
          closestPointOnTri(_cCenter, _v0, _v1, _v2, _cQ);
          _cDiff.subVectors(_cCenter, _cQ);
          const d2 = _cDiff.lengthSq();
          if (d2 >= radius * radius || d2 < 1e-10) continue;
          const dist = Math.sqrt(d2);
          _cDiff.multiplyScalar(1 / dist);
          if (_cDiff.x * tr[9] + _cDiff.y * tr[10] + _cDiff.z * tr[11] < 0.05) continue;
          const pen = radius - dist;
          pos.x += _cDiff.x * pen;
          pos.z += _cDiff.z * pen;
          _cCenter.x += _cDiff.x * pen;
          _cCenter.z += _cDiff.z * pen;
          hitNormal = new THREE.Vector3(_cDiff.x, 0, _cDiff.z).normalize();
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

  /**
   * Dedicated Spine, Boxjump & Hip Transfer detector for BMX / Skate launch & mid-air trajectory calculation.
   * Scans:
   *   1) Directly across the crest (+-22 deg, 0.65..5.2 m) for a Spine / Boxjump backside landing transition.
   *   2) Wide hip fan (+-26..102 deg left/right, 1.0..6.2 m) for diagonal & 90-deg Hip Transfers (biased by steerInput).
   * Returns exact sweet-spot landing point { x, y, z, normal, downYaw, dist, kind } or null.
   */
  findSpineOrHipTransfer(pos, approachDir, takeoffNormal, steerInput = 0) {
    // Compute clean horizontal approach vector (fall back to -takeoffNormal horizontally when climbing steep 85-90 deg spine!)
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
      // Blend gently with across-crest direction if riding straight up a steep spine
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

    // --- PASS 1: SPINE / BOXJUMP BACKSIDE TRANSFER (straight ahead across the crest) ---
    let bestSpine = null;
    let bestSpineScore = Infinity;
    const spineAngles = [0, 0.18, -0.18, 0.36, -0.36];
    for (let ai = 0; ai < spineAngles.length; ai++) {
      const ang = spineAngles[ai];
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = ax * ca + az * sa;
      const dz = -ax * sa + az * ca;

      for (let dist = 0.65; dist <= 5.2; dist += 0.45) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this.sampleGround(sx, pos.y + 0.55, sz, 4.4);
        if (!hit) continue;
        // Must be a rideable transition slope (not flat ground, not vertical wall)
        if (hit.normal.y < 0.16 || hit.normal.y > 0.92) continue;
        // Must be a DIFFERENT slope than our takeoff face (opposite side of spine/box!)
        const sameFaceDot = hit.normal.x * tnx + hit.normal.y * tny + hit.normal.z * tnz;
        if (sameFaceDot > 0.72) continue;

        const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
        if (nhLen < 0.18) continue;
        const nhx = hit.normal.x / nhLen;
        const nhz = hit.normal.z / nhLen;
        const align = nhx * dx + nhz * dz;
        // Backside landing slope MUST face away from takeoff along our jump direction!
        if (align < 0.38) continue;

        const drop = pos.y - hit.y;
        if (drop < -0.35 || drop > 4.0) continue;

        // Sweet-spot scoring: prefer upper-mid curved transition (~0.45..1.5 m below crest, ny ~ 0.45..0.78)
        const sweetDropErr = Math.abs(drop - 0.85);
        const sweetNyErr = Math.abs(hit.normal.y - 0.58);
        const score = dist * 0.38 + sweetDropErr * 0.85 + sweetNyErr * 1.4 + Math.abs(ang) * 1.6 - align * 1.5;
        if (score < bestSpineScore) {
          bestSpineScore = score;
          bestSpine = {
            x: sx,
            y: hit.y,
            z: sz,
            normal: hit.normal,
            downYaw: Math.atan2(nhx, nhz),
            dist,
            kind: dist <= 2.7 ? 'SPINE TRANSFER' : 'TRANSFER',
          };
        }
      }
    }
    // If we are NOT deliberately steering hard sideways away from a spine, take the clean spine/box transfer!
    if (bestSpine && Math.abs(steerInput) < 0.62) {
      return bestSpine;
    }

    // --- PASS 2: HIP TRANSFER (diagonal 35-deg & 90-deg adjacent transitions left/right!) ---
    let bestHip = null;
    let bestHipScore = Infinity;
    const hipDegs = [26, -26, 40, -40, 56, -56, 72, -72, 90, -90, 105, -105];
    for (let ai = 0; ai < hipDegs.length; ai++) {
      const ang = THREE.MathUtils.degToRad(hipDegs[ai]); // +ang = RIGHT (-X when +Z fwd)? Check: dx = ax*ca + az*sa -> for (0,1), +ang gives (+sa, ca) = LEFT (+X)!
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const dx = ax * ca + az * sa;
      const dz = -ax * sa + az * ca;

      // steerInput > 0 = RIGHT (ang < 0), steerInput < 0 = LEFT (ang > 0)
      const sideSign = -Math.sign(ang); // +1 if this ray is to the RIGHT, -1 if LEFT
      const steerMatch = steerInput * sideSign;
      // Without steer input, only grab tight nearby hips (<= 72 deg); with steer input toward that side, allow full 105 deg hips!
      if (Math.abs(hipDegs[ai]) > 72 && steerMatch < 0.18) continue;
      if (Math.abs(steerInput) > 0.35 && steerMatch < -0.15) continue;

      for (let dist = 1.1; dist <= 6.0; dist += 0.50) {
        const sx = pos.x + dx * dist;
        const sz = pos.z + dz * dist;
        const hit = this.sampleGround(sx, pos.y + 0.65, sz, 4.5);
        if (!hit) continue;
        if (hit.normal.y < 0.16 || hit.normal.y > 0.91) continue;

        // Must be a genuinely angled/different transition face (catches 37 deg diagonal hips AND 90 deg hips!)
        const sameFaceDot = hit.normal.x * tnx + hit.normal.y * tny + hit.normal.z * tnz;
        if (sameFaceDot > 0.84) continue;

        const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
        if (nhLen < 0.18) continue;
        const nhx = hit.normal.x / nhLen;
        const nhz = hit.normal.z / nhLen;
        const align = nhx * dx + nhz * dz;
        if (align < 0.10) continue;

        const drop = pos.y - hit.y;
        if (drop < -0.45 || drop > 4.2) continue;

        const sweetDropErr = Math.abs(drop - 0.85);
        const steerBonus = steerMatch * 2.2;
        const score = dist * 0.48 + sweetDropErr * 0.8 + Math.abs(ang) * 0.75 - align * 1.4 - steerBonus;
        if (score < bestHipScore) {
          bestHipScore = score;
          bestHip = {
            x: sx,
            y: hit.y,
            z: sz,
            normal: hit.normal,
            downYaw: Math.atan2(nhx, nhz),
            dist,
            kind: 'HIP TRANSFER',
          };
        }
      }
    }
    return bestHip || bestSpine;
  }

  /**
   * Automatic ballistic Wallride detector:
   * - Requires jumping TOWARD a near-vertical wall (|ny| <= 0.28) at an angle of at least ~45 deg to the wall face (into >= 0.68).
   * - Computes exact ballistic impact height yHit = pos.y + vel.y * tHit - 0.5 * g * tHit^2.
   * - Verifies solid wall geometry exists at BOTH yHit AND yHit + 0.34 m (and that rider is NOT going to land on top of a ledge/deck!).
   * - Returns null if the jump clears the wall or would land on top -> bike NEVER pre-tilts prematurely!
   */
  findWallrideCandidate(pos, vel, gravity = 19.0, maxDist = 2.6) {
    const hSpd = Math.hypot(vel.x, vel.z);
    if (hSpd < 2.0) return null;

    const hDirX = vel.x / hSpd;
    const hDirZ = vel.z / hSpd;
    const rayDir = new THREE.Vector3(hDirX, 0, hDirZ);
    const rayOrig = new THREE.Vector3(pos.x, pos.y + 0.32, pos.z);

    // Probe horizontally along velocity to detect an upcoming steep/vertical wall
    const hit = this._raycast3D(rayOrig, rayDir, maxDist, null, -1);
    if (!hit) return null;
    if (Math.abs(hit.normal.y) > 0.28) return null; // Must be a steep wall (>= 74 deg), not a ramp or bank

    const nhLen = Math.hypot(hit.normal.x, hit.normal.z);
    if (nhLen < 0.70) return null;
    const nhx = hit.normal.x / nhLen;
    const nhz = hit.normal.z / nhLen;

    // Angle between horizontal travel direction and the wall face:
    //   into = sin(angleToWall) = -(hDir . nh). Require >= ~43 deg into the wall (into >= 0.68),
    //   so riding/jumping nearly parallel alongside a wall NEVER sucks you onto it!
    const into = -(hDirX * nhx + hDirZ * nhz);
    if (into < 0.68) return null;

    const tHit = hit.dist / hSpd;
    if (tHit > 0.44) return null;

    // Exact ballistic height when reaching the wall plane
    const yHit = pos.y + vel.y * tHit - 0.5 * gravity * tHit * tHit;
    const floorHit = this.sampleGround(hit.point.x + nhx * 0.45, Math.max(pos.y, yHit) + 0.5, hit.point.z + nhz * 0.45, 8.0);
    const floorY = floorHit ? floorHit.y : 0;
    if (yHit < floorY + 0.18) return null; // Would land on the floor before hitting the wall face

    // Verify solid wall exists AT yHit AND at yHit + 0.34 m above it (guarantees we hit the wall face, NOT over the top!)
    const wallNormal = new THREE.Vector3(nhx, 0, nhz);
    const negWallN = new THREE.Vector3(-nhx, 0, -nhz);
    const probeAtY = new THREE.Vector3(hit.point.x + nhx * 0.58, yHit, hit.point.z + nhz * 0.58);
    const hitMid = this._raycast3D(probeAtY, negWallN, 0.90, wallNormal, 0.75);
    if (!hitMid) return null;

    const probeAbove = new THREE.Vector3(hit.point.x + nhx * 0.58, yHit + 0.34, hit.point.z + nhz * 0.58);
    const hitAbove = this._raycast3D(probeAbove, negWallN, 0.90, wallNormal, 0.75);
    if (!hitAbove) return null; // Near or above top edge -> do NOT pre-tilt, rider clears/lands on top!

    // Extra deck-landing guard: if there is an elevated walkable deck near the top edge (NOT the floor behind a thin wall!)
    // and our parabolic arc clears it to land on top, reject wallride so bike stays 100% level!
    const yApex = pos.y + (vel.y > 0 ? (vel.y * vel.y) / (2 * gravity) : 0);
    const deckBehind = this.sampleGround(hit.point.x - nhx * 0.32, Math.max(yApex, yHit) + 0.45, hit.point.z - nhz * 0.32, 1.4);
    if (deckBehind && deckBehind.normal.y > 0.80 && deckBehind.y > floorY + 0.22 && yApex >= deckBehind.y + 0.06 && yHit >= deckBehind.y - 0.26) {
      return null;
    }

    const distPerp = Math.max(0, (pos.x - hitMid.point.x) * nhx + (pos.z - hitMid.point.z) * nhz);
    return {
      point: hitMid.point,
      normal: hitMid.normal.clone().normalize(),
      wallHorizNormal: wallNormal,
      matType: hitMid.matType,
      yHit,
      tHit,
      distPerp,
      into,
    };
  }
}
