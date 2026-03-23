const SCOPES = [
  "cosmic-queries",
  "discovery-engine",
  "launch-risk",
  "globe-3d",
  "formulas",
  "core",
  "shared",
  "infra",
];

module.exports = {
  extends: ["@commitlint/config-conventional"],
  plugins: [
    {
      rules: {
        "scope-hierarchy": ({ scope }) => {
          if (!scope) return [false, "scope is required"];
          const main = scope.split("/")[0];
          return [
            SCOPES.includes(main),
            `scope "${scope}" must start with: ${SCOPES.join(", ")}`,
          ];
        },
      },
    },
  ],
  rules: {
    "scope-empty": [2, "never"],
    "scope-enum": [0], // disabled -- replaced by scope-hierarchy
    "scope-hierarchy": [2, "always"],
  },
};
