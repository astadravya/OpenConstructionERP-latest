import { describe, it, expect } from 'vitest';
import { computeExtents, withoutFarOutliers, OUTLIER_MIN_ENTITIES } from '../viewport';
import type { DxfEntity } from '../../api';

function line(id: string, x: number, y: number, len = 1000): DxfEntity {
  return { id, type: 'LINE', layer: '0', color: 7, start: { x, y }, end: { x: x + len, y } };
}

/** A 60 m x 40 m building drawn in millimetres as a grid of lines. */
function building(count = 400): DxfEntity[] {
  const out: DxfEntity[] = [];
  for (let i = 0; i < count; i++) {
    out.push(line(`b${i}`, (i % 20) * 3000, Math.floor(i / 20) * 2000));
  }
  return out;
}

describe('computeExtents ignores far-off stray objects', () => {
  it('frames the building, not a stray line 10 km away', () => {
    const entities = [...building(), line('stray', 2_327_684, 10_423_086)];
    const ext = computeExtents(entities);
    expect(ext.maxX).toBeLessThan(70_000);
    expect(ext.maxY).toBeLessThan(50_000);
    expect(ext.minX).toBe(0);
  });

  it('keeps a title block drawn next to the plan', () => {
    // Title block 20 m to the right of a 58 m wide plan: inside the reach.
    const entities = [...building(), line('title1', 78_000, 0, 10_000), line('title2', 78_000, 5000, 10_000)];
    const ext = computeExtents(entities);
    expect(ext.maxX).toBe(88_000);
  });

  it('keeps two plans side by side when both are substantial', () => {
    const left = building();
    const right = building().map((e, i) => ({
      ...e,
      id: `r${i}`,
      start: { x: e.start!.x + 500_000, y: e.start!.y },
      end: { x: e.end!.x + 500_000, y: e.end!.y },
    }));
    const ext = computeExtents([...left, ...right]);
    expect(ext.minX).toBe(0);
    expect(ext.maxX).toBe(558_000);
  });

  it('leaves small drawings untouched, strays included', () => {
    const few = building(OUTLIER_MIN_ENTITIES - 2);
    const ext = computeExtents([...few, line('stray', 1_000_000, 1_000_000)]);
    expect(ext.maxX).toBe(1_001_000);
  });

  it('returns the input when nothing would be kept or the core has no size', () => {
    const same = Array.from({ length: 60 }, () => ({ minX: 5, minY: 5, maxX: 5, maxY: 5 }));
    expect(withoutFarOutliers(same)).toBe(same);
  });
});
