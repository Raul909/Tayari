import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";

/** Imports point one way: app → features → components, hooks → lib. See README.md. */
function mayNotImport(files, folders) {
  const patterns = folders.map((folder) => ({
    group: [`@/${folder}/**`],
    message: `This folder sits below ${folder}/ and may not depend on it.`,
  }));
  return { files, rules: { "no-restricted-imports": ["error", { patterns }] } };
}

const eslintConfig = defineConfig([
  ...nextVitals,
  mayNotImport(["src/lib/**"], ["app", "features", "components", "hooks"]),
  mayNotImport(["src/components/**", "src/hooks/**"], ["app", "features"]),
  mayNotImport(["src/features/**"], ["app"]),
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
