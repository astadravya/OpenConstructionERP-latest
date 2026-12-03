// DDC-CWICR-OE: DataDrivenConstruction · OpenConstructionERP​‌‍⁠​‌‍⁠​‌‍⁠​‌‍⁠
// Copyright (c) 2026 Artem Boiko / DataDrivenConstruction
//
// Modified for white-label use: every mark, wordmark and lockup below reads
// the organization's name, icon and logo from `config/brand.ts` instead of
// the upstream brand kit. Exports and props match upstream so callers compile.
import clsx from 'clsx';
import { BRAND, brandInitials } from '@/config/brand';
import { publicAsset } from '../lib/publicAsset';

type LogoSize = 'xs' | 'sm' | 'md' | 'lg' | 'xl';

interface LogoProps {
  size?: LogoSize;
  /** Short scale-in entrance. */
  animate?: boolean;
  /** Accepted for upstream callers; the brand icon has one variant. */
  tone?: 'auto' | 'light' | 'dark';
  className?: string;
}

/* Icon sizes — compact so the text dominates */
const sizeMap: Record<LogoSize, string> = {
  xs: 'h-5 w-5',
  sm: 'h-6 w-6',
  md: 'h-7 w-7',
  lg: 'h-10 w-10',
  xl: 'h-14 w-14',
};

const animateStyle = { animation: 'oeBgScale 450ms cubic-bezier(0.34,1.56,0.64,1) both' };

/**
 * Brand icon, from `config/brand.ts`.
 *
 * Shows the organization's square icon (`BRAND.icon`) when one is
 * configured; otherwise a monogram tile (the brand initials on the primary
 * colour), so the app never shows the upstream logo.
 */
export function Logo({ size = 'md', animate = false, className }: LogoProps) {
  const style = animate ? animateStyle : undefined;

  if (BRAND.icon) {
    return (
      <div
        className={clsx(sizeMap[size], 'relative shrink-0', className)}
        style={style}
        data-testid="oe-logo-mark"
      >
        <img
          src={publicAsset(BRAND.icon)}
          alt={BRAND.name}
          className="h-full w-full object-contain"
          draggable={false}
        />
      </div>
    );
  }

  return (
    <div
      className={clsx(sizeMap[size], 'relative shrink-0', className)}
      style={style}
      role="img"
      aria-label={BRAND.name}
      data-testid="oe-logo-mark"
    >
      <svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg" className="w-full h-full">
        <rect x="32" y="32" width="448" height="448" rx="96" fill={BRAND.primaryColor} />
        <text
          x="256"
          y="256"
          textAnchor="middle"
          dominantBaseline="central"
          fill="#fff"
          fontSize="210"
          fontWeight="800"
          fontFamily="'Plus Jakarta Sans', system-ui, sans-serif"
        >
          {brandInitials()}
        </text>
      </svg>
    </div>
  );
}

/* ── Wordmark ──────────────────────────────────────────────────────────── */

/* Text sizes — larger than icon to make the name prominent */
const textSizeMap: Record<LogoSize, string> = {
  xs: 'text-[15px] leading-none',
  sm: 'text-[16px] leading-none',
  md: 'text-[17px] leading-none',
  lg: 'text-xl leading-none',
  xl: 'text-2xl leading-none',
};

const BRAND_FONT = "'Plus Jakarta Sans', system-ui, sans-serif";

/** The brand name as text. */
export function Wordmark({ size = 'md', className }: { size?: LogoSize; className?: string }) {
  return (
    <span
      className={clsx(
        textSizeMap[size],
        'font-semibold text-content-primary whitespace-nowrap tracking-tight',
        className,
      )}
      style={{ fontFamily: BRAND_FONT, letterSpacing: '-0.02em' }}
    >
      {BRAND.name}
    </span>
  );
}

/* ── LogoWithText ──────────────────────────────────────────────────────── */

interface LogoWithTextProps extends LogoProps {
  showVersion?: boolean;
}

const gapSizeMap: Record<LogoSize, string> = {
  xs: 'gap-1.5',
  sm: 'gap-2',
  md: 'gap-2',
  lg: 'gap-2.5',
  xl: 'gap-3',
};

const logoHeightMap: Record<LogoSize, string> = {
  xs: 'h-5',
  sm: 'h-6',
  md: 'h-8',
  lg: 'h-10',
  xl: 'h-14',
};

/**
 * Brand logo + name. Uses the wide logo (`BRAND.logo`) when configured,
 * otherwise the icon followed by the brand name.
 */
export function LogoWithText({ size = 'md', animate, className }: LogoWithTextProps) {
  if (BRAND.logo) {
    return (
      <img
        src={publicAsset(BRAND.logo)}
        alt={BRAND.name}
        className={clsx('block w-auto max-w-full object-contain', logoHeightMap[size], className)}
        style={animate ? animateStyle : undefined}
        draggable={false}
      />
    );
  }
  return (
    <div className={clsx('flex items-center', gapSizeMap[size], className)}>
      <Logo size={size} animate={animate} />
      <Wordmark size={size} />
    </div>
  );
}

/* ── Academy mark ──────────────────────────────────────────────────────── */

/**
 * Mark beside the upstream courses and academy links. Shows the brand icon
 * so no upstream mark appears in the app.
 */
export function AcademyMark({ className }: { className?: string }) {
  return <Logo className={clsx('!h-4 !w-4', className)} />;
}

/* ── App lockup ────────────────────────────────────────────────────────── */

const LOCKUP = {
  nav: { size: 'sm' as LogoSize },
  lg: { size: 'lg' as LogoSize },
} as const;

/** Brand lockup for app chrome (sidebar, sign-in, loading screens). */
export function BrandLockup({
  size = 'nav',
  animate,
  className,
}: {
  size?: keyof typeof LOCKUP;
  animate?: boolean;
  className?: string;
}) {
  return <LogoWithText size={LOCKUP[size].size} animate={animate} className={className} />;
}
