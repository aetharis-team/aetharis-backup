/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: "no-cross-module-imports",
      comment: "Modules must not import from each other (use shared/ instead)",
      severity: "error",
      from: { path: "^src/modules/([^/]+)/" },
      to: {
        path: "^src/modules/([^/]+)/",
        pathNot: "^src/modules/$1/",
      },
    },
    {
      name: "no-direct-api-client-in-components",
      comment: "Components (.tsx) must use hooks, not apiClient directly",
      severity: "error",
      from: { path: "\\.tsx$", pathNot: "(App\\.tsx|\\.test\\.tsx)$" },
      to: { path: "^src/api/client" },
    },
    {
      name: "no-direct-api-client-in-hooks",
      comment: "Hooks must use module api.ts, not apiClient directly",
      severity: "error",
      from: { path: "/modules/[^/]+/hooks\\.ts$" },
      to: { path: "^src/api/client" },
    },
    {
      name: "no-circular",
      comment: "No circular dependencies",
      severity: "error",
      // Known cycle excluded: api/client <-> store/auth (interceptor needs token)
      from: { pathNot: "^src/(api/client|store/auth)\\.ts$" },
      to: { circular: true },
    },
  ],
  options: {
    doNotFollow: {
      path: "node_modules",
    },
    tsPreCompilationDeps: true,
    tsConfig: {
      fileName: "tsconfig.json",
    },
    enhancedResolveOptions: {
      exportsFields: ["exports"],
      conditionNames: ["import", "require", "node", "default"],
    },
  },
};
