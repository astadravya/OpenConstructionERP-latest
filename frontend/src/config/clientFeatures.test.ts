// What the BEL client build leaves out: whole menu groups, their screens, and
// every video. The shared tests run with all of it on (see src/test/setup.ts).
import { describe, expect, it, vi } from 'vitest';

async function withClientBuild() {
  const actual = await vi.importActual<typeof import('./clientFeatures')>('./clientFeatures');
  vi.resetModules();
  vi.doMock('@/config/clientFeatures', () => actual);
  const nav = await import('@/app/layout/navCatalog');
  const widgets = await import('@/features/dashboard/widgetRegistry');
  return { actual, nav, widgets };
}

describe('BEL client build', () => {
  it('turns videos off and hides the six menu groups', async () => {
    const { actual, nav } = await withClientBuild();
    expect(actual.CLIENT_FEATURES.videos).toBe(false);
    const ids = nav.navGroups.map((g) => g.id);
    for (const id of ['grp_learn', 'grp_automation_ai', 'grp_rate_buildup', 'grp_real_estate', 'grp_esg', 'grp_survey']) {
      expect(ids).not.toContain(id);
    }
    expect(ids).toContain('grp_estimating');
  });

  it('blocks the hidden screens and the video pages, not the Learn screens or core work', async () => {
    const { nav } = await withClientBuild();
    for (const path of ['/ai-agents', '/ai-agents/catalogue', '/labor-rates', '/property-dev/dashboards', '/esg', '/carbon', '/survey', '/videos', '/courses', '/projects/abc/carbon']) {
      expect(nav.isBlockedRoute(path)).toBe(true);
    }
    for (const path of ['/', '/projects', '/projects/new', '/boq', '/cases', '/packs', '/chatter', '/schedule']) {
      expect(nav.isBlockedRoute(path)).toBe(false);
    }
  });

  it('drops the videos card and the other-countries cases card from the dashboard', async () => {
    const { widgets } = await withClientBuild();
    expect(widgets.DASHBOARD_WIDGET_IDS).not.toContain('watch_share');
    expect(widgets.DASHBOARD_WIDGET_IDS).not.toContain('cases_market');
    expect(widgets.DASHBOARD_WIDGET_IDS).toContain('continue_work');
  });
});
