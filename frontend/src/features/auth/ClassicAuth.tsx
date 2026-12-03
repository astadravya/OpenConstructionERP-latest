// DDC-CWICR-OE: DataDrivenConstruction · OpenConstructionERP
// Copyright (c) 2026 Artem Boiko / DataDrivenConstruction
/**
 * The sign-in pages in the Classic interface style: a calm side panel with
 * plain facts and a footer with version, links and the operator. Both render
 * on every look but are shown by CSS only under html[data-look="classic"]
 * (index.css, "Classic auth"), where the decorative standard panel is hidden.
 */
import { useTranslation } from 'react-i18next';
import { APP_VERSION } from '@/shared/lib/version';
import { useBrandingStore } from '@/stores/useBrandingStore';
import { BRAND } from '@/config/brand';
import { AuthBrandPanel } from './AuthBrandPanel';

// White-label: the side panel shows the organization's welcome text from
// BRAND.loginBanner, and the footer links come from config/brand.ts.
export function ClassicAuthAside() {
  return (
    <aside className="oe-auth-classic-only oe-auth-aside" aria-hidden={false}>
      <div className="oe-auth-aside-inner">
        <AuthBrandPanel variant="compact" />
      </div>
    </aside>
  );
}

export function ClassicAuthFooter() {
  const { t } = useTranslation();
  const operator = useBrandingStore((s) => s.companyName) || BRAND.organization;
  return (
    <footer className="oe-auth-classic-only oe-auth-footer">
      <span className="tabular-nums">v{APP_VERSION}</span>
      {BRAND.docsUrl && (
        <>
          <span aria-hidden>·</span>
          <a href={BRAND.docsUrl} target="_blank" rel="noopener noreferrer">
            {t('auth_classic.docs', { defaultValue: 'Docs' })}
          </a>
        </>
      )}
      <span aria-hidden>·</span>
      <a href="/api/health" target="_blank" rel="noopener noreferrer">
        {t('auth_classic.status', { defaultValue: 'Status' })}
      </a>
      {BRAND.privacyUrl && (
        <>
          <span aria-hidden>·</span>
          <a href={BRAND.privacyUrl} target="_blank" rel="noopener noreferrer">
            {t('auth_classic.privacy', { defaultValue: 'Privacy' })}
          </a>
        </>
      )}
      {operator && (
        <>
          <span aria-hidden>·</span>
          <span>{operator}</span>
        </>
      )}
    </footer>
  );
}
