/** Same rules as MobileRegisterRequest in backend/app/schema/request/mobile/auth.py. */
export function passwordProblems(password: string): string[] {
  const problems: string[] = []
  if (password.length < 8) problems.push('8 caractères minimum')
  if (password.length > 128) problems.push('128 caractères maximum')
  if (!/[A-Z]/.test(password)) problems.push('une majuscule')
  if (!/[a-z]/.test(password)) problems.push('une minuscule')
  if (!/\d/.test(password)) problems.push('un chiffre')
  if (!/[^A-Za-z0-9]/.test(password)) problems.push('un caractère spécial')
  return problems
}
