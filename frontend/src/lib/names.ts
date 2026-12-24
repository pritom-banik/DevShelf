// Same rules as the backend (app/validation.py). The backend checks again.
const PYPI = /^(?:[A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])$/;
const NPM_PART = "[a-z0-9][a-z0-9._~-]*";
const NPM = new RegExp(`^(?:@${NPM_PART}/)?${NPM_PART}$`);

export function nameProblem(manager: "pip" | "npm", raw: string): string | null {
  const name = raw.trim();
  if (!name) return null;
  if (/^-/.test(name)) return "Names cannot start with a dash.";
  if (/[\\/:]{2}|^[a-z]+:|[\\]|\.\./i.test(name)) return "Type only the package name, not a link or a folder path.";
  if (/[\s;&|<>`$%^"'()!*,]/.test(name)) return "Package names cannot contain spaces or special symbols.";
  if (manager === "pip") return PYPI.test(name) ? null : "PyPI names use letters, numbers, . _ and - only.";
  if (name.length > 214) return "npm names can be at most 214 characters.";
  if (/[A-Z]/.test(name)) return "npm package names are lowercase.";
  return NPM.test(name) ? null : "npm names use lowercase letters, numbers, . _ ~ - and an optional @scope/.";
}

export const PROTECTED: Record<string, string[]> = { pip: ["pip", "setuptools", "wheel"], npm: ["npm", "corepack"] };
