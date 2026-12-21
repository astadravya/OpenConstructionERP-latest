import { describe, expect, it } from 'vitest';
import * as THREE from 'three';

import { medianPoint, robustUnion } from '../robustBounds';

function box(cx: number, cy: number, cz: number, size = 1): THREE.Box3 {
  const half = size / 2;
  return new THREE.Box3(
    new THREE.Vector3(cx - half, cy - half, cz - half),
    new THREE.Vector3(cx + half, cy + half, cz + half),
  );
}

/** A 40 m x 20 m "building" of wall boxes placed at survey coordinates. */
function building(ox: number, oz: number): THREE.Box3[] {
  const out: THREE.Box3[] = [];
  for (let i = 0; i < 40; i++) out.push(box(ox + (i % 10) * 4, 700 + Math.floor(i / 10) * 3, oz + (i % 5) * 4, 3));
  return out;
}

describe('robustUnion', () => {
  it('ignores a stray object at the origin when the model sits at survey coordinates', () => {
    const boxes = [...building(787_760, -1_544_940), box(-11, 6, -22, 3)];
    const u = robustUnion(boxes);
    expect(u.min.x).toBeGreaterThan(787_000);
    expect(u.getSize(new THREE.Vector3()).length()).toBeLessThan(100);
  });

  it('ignores a few objects modelled on the wrong level, hundreds of metres away', () => {
    // A real structural model: a 150 m building and three steel parts left
    // ~690 m below it. Framing all of them pushed the building off screen.
    const boxes: THREE.Box3[] = [];
    for (let i = 0; i < 400; i++) boxes.push(box((i % 20) * 7, 700 + Math.floor(i / 100) * 4, Math.floor(i / 20) * 7, 3));
    boxes.push(box(10, 12, 60), box(11, 12, 60), box(12, 12, 60));
    const u = robustUnion(boxes);
    expect(u.min.y).toBeGreaterThan(690);
  });

  it('keeps every box of an ordinary model', () => {
    const boxes = building(0, 0);
    const plain = new THREE.Box3();
    for (const b of boxes) plain.union(b);
    expect(robustUnion(boxes).equals(plain)).toBe(true);
  });

  it('keeps all buildings of a spread-out site', () => {
    const boxes = [...building(0, 0), ...building(300, 0), ...building(0, 300), ...building(300, 300)];
    const u = robustUnion(boxes);
    expect(u.max.x).toBeGreaterThan(330);
    expect(u.max.z).toBeGreaterThan(310);
  });

  it('unions everything when there are too few boxes to judge', () => {
    const u = robustUnion([box(0, 0, 0), box(1_000_000, 0, 0)]);
    expect(u.max.x).toBeGreaterThan(999_999);
  });

  it('skips empty boxes and returns an empty box for no input', () => {
    expect(robustUnion([]).isEmpty()).toBe(true);
    expect(robustUnion([new THREE.Box3()]).isEmpty()).toBe(true);
  });
});

describe('medianPoint', () => {
  it('is not pulled by a single far point', () => {
    const p = medianPoint([
      new THREE.Vector3(10, 0, 0),
      new THREE.Vector3(11, 0, 0),
      new THREE.Vector3(12, 0, 0),
      new THREE.Vector3(1e6, 0, 0),
    ]);
    expect(p.x).toBeCloseTo(11.5);
  });
});
