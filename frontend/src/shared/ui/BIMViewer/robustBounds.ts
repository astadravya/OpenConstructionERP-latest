// DDC-CWICR-OE: DataDrivenConstruction · OpenConstructionERP​‌‍⁠​‌‍⁠​‌‍⁠​‌‍⁠
// Copyright (c) 2026 Artem Boiko / DataDrivenConstruction
/**
 * robustBounds — model framing that is not thrown off by a stray object.
 *
 * Models exported at survey (shared) coordinates sit hundreds of kilometres
 * from the origin. A Revit IFC export often leaves one object behind at the
 * origin as well (the site's own geometry, a fence or a gate), so the plain
 * union of every mesh box spans the whole distance and "fit all" frames a
 * box so large that the building shrinks to an invisible dot.
 *
 * `robustUnion` drops boxes whose centre lies far outside the cluster the
 * rest of the model forms before taking the union. "Far" is relative to the
 * model itself: more than {@link OUTLIER_FACTOR} times the larger of the
 * radius that holds 90% of the box centres and the median box size. Because
 * the radius is the 90th percentile, at most a tenth of the boxes can ever be
 * dropped, so a spread-out campus model keeps every building.
 */
import * as THREE from 'three';

/** How far outside the model's own extent a box must sit to be ignored. */
export const OUTLIER_FACTOR = 10;

/** Below this many boxes there is no cluster to judge against: union them all. */
const MIN_BOXES_FOR_OUTLIERS = 3;

/** Distance from the origin past which geometry is treated as survey-placed. */
export const FAR_FROM_ORIGIN = 1000;

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid]! : (sorted[mid - 1]! + sorted[mid]!) / 2;
}

/** Per-axis median of a set of points (a robust centre). Empty input gives the origin. */
export function medianPoint(points: THREE.Vector3[]): THREE.Vector3 {
  if (points.length === 0) return new THREE.Vector3();
  return new THREE.Vector3(
    median(points.map((p) => p.x)),
    median(points.map((p) => p.y)),
    median(points.map((p) => p.z)),
  );
}

/**
 * Union of `boxes`, leaving out boxes that sit far away from the rest.
 * Empty or non-finite boxes are skipped. Returns an empty box when nothing
 * usable is left.
 */
export function robustUnion(boxes: THREE.Box3[]): THREE.Box3 {
  const usable = boxes.filter(
    (b) => !b.isEmpty() && Number.isFinite(b.min.x) && Number.isFinite(b.max.x),
  );
  const out = new THREE.Box3();
  if (usable.length < MIN_BOXES_FOR_OUTLIERS) {
    for (const b of usable) out.union(b);
    return out;
  }
  const centres = usable.map((b) => b.getCenter(new THREE.Vector3()));
  const centre = medianPoint(centres);
  const distances = centres.map((c) => c.distanceTo(centre));
  const sortedDistances = [...distances].sort((a, b) => a - b);
  const coreRadius = sortedDistances[Math.floor(0.9 * (sortedDistances.length - 1))]!;
  const typicalSize = median(usable.map((b) => b.getSize(new THREE.Vector3()).length()));
  const limit = OUTLIER_FACTOR * Math.max(coreRadius, typicalSize);
  usable.forEach((b, i) => {
    if (!(limit > 0) || distances[i]! <= limit) out.union(b);
  });
  return out;
}
