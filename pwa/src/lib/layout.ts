/**
 * CSS equivalents of mobile/lib/core/extensions/responsive_extensions.dart, so
 * measurements can be ported from the Flutter widgets as they are written there.
 * They resolve against the --w / --h variables of the app frame (styles.css).
 */

/** context.heightCalculated(x): x scaled from an 852 pt tall design. */
export const hc = (x: number) => `calc(var(--h) * ${x / 852})`

/** context.widthCalculated(x): x scaled from a 393 pt wide design. */
export const wc = (x: number) => `calc(var(--w) * ${x / 393})`

/** context.height * fraction (MediaQuery height). */
export const vh = (fraction: number) => `calc(var(--h) * ${fraction})`

/** context.hPadding(): width * 0.06, clamped to [24, 40]. */
export const H_PAD = 'var(--hpad)'

/** context.sectionSpacing(): height * 0.02. */
export const SECTION_SPACING = 'var(--section-spacing)'

/** context.iconSize(): width * 0.055, clamped to [20, 26] (in px). */
export const ICON_SIZE = 'var(--icon-size)'
