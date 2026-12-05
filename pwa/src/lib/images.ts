/** Assets copied from mobile/assets/images (AppImages in core/constants/images.dart). */

export const MC_LOGO_WHITE = '/images/MC_white.png'

export const ONBOARDING_IMAGES = Array.from(
  { length: 13 },
  (_, i) => `/images/onboarding/${i + 1}.webp`,
)

/** Same as `onboardingImages[Random().nextInt(length)]` in the login/register pages. */
export function randomOnboardingImage(): string {
  return ONBOARDING_IMAGES[Math.floor(Math.random() * ONBOARDING_IMAGES.length)]
}

/** Shuffled copy, like `List.of(pool)..shuffle(Random.secure())`. */
export function shuffledOnboardingImages(): string[] {
  const pool = [...ONBOARDING_IMAGES]
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[pool[i], pool[j]] = [pool[j], pool[i]]
  }
  return pool
}
