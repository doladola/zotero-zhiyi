import js from "@eslint/js";
import globals from "globals";
const shared = Object.fromEntries(
  "Zotero Services Components endpoint validate parse active fields translationLines translation merge eligible source pending request generation stopped observer working last count failed queue timers recent writes notify add views compactExtra read login cancelTasks snapshot enqueue"
    .split(" ")
    .map((name) => [name, "writable"]),
);
export default [
  js.configs.recommended,
  {
    files: ["src/**/*.js"],
    languageOptions: {
      sourceType: "script",
      globals: { ...globals.browser, ...shared },
    },
    rules: {
      "no-redeclare": ["error", { builtinGlobals: false }],
      "no-unused-vars": ["error", { vars: "local" }],
    },
  },
  {
    files: ["tests/upgrades/probe.js"],
    languageOptions: { sourceType: "script" },
  },
  { files: ["tests/**/*.cjs"], languageOptions: { globals: globals.node } },
];
