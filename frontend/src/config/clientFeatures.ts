/**
 * Client build switches: which parts of the product this client's build
 * leaves out. Set per client branch, like `brand.ts` (this copy is the BEL
 * build on `client/bel`).
 *
 * - `videos: false` removes every video: the Video guides and Courses pages,
 *   the "Videos for this step" strip and "Watch how" chips on screens, the
 *   videos on the dashboard, in cases and in the project journey, and the
 *   course results in the search palette.
 * - `hiddenNavGroups` takes whole menu groups out of the sidebar, the menu
 *   editor and the search palette. For every group but Learn, its screens
 *   are blocked too: opening one by its address goes back to the dashboard.
 *   Learn's screens (packs, cases) stay reachable from the dashboard cards.
 *
 * Group ids are the `id` values in `app/layout/navCatalog.ts`.
 */

export interface ClientFeatures {
  videos: boolean;
  /** Held to one country (the server's market profile does the data side):
   *  drops the "Cases for your market" card that offers every other country. */
  singleCountry: boolean;
  hiddenNavGroups: readonly string[];
}

export const CLIENT_FEATURES: Readonly<ClientFeatures> = {
  videos: false,
  singleCountry: true,
  hiddenNavGroups: [
    'grp_learn', // Learn
    'grp_automation_ai', // Automation & AI (AI agents, advisor, chat, pipelines)
    'grp_rate_buildup', // Rate Build-up
    'grp_real_estate', // Real Estate
    'grp_esg', // ESG & Carbon
    'grp_survey', // Survey & Land
  ],
};

/** Groups whose screens are hidden from the menu but still open by address. */
export const MENU_ONLY_HIDDEN_GROUPS: ReadonlySet<string> = new Set(['grp_learn']);

/** Screens that only exist to show videos. */
export const VIDEO_ROUTES: readonly string[] = ['/videos', '/courses'];
