import { useState } from "react";
import { useTranslation } from "react-i18next";
import Table from "@/shared/components/Table";
import Pagination from "@/shared/components/Pagination";
import Select from "@/shared/components/Select";
import Badge from "@/shared/components/Badge";
import { useUsers, useUpdateUserRole } from "../api";
import type { Column } from "@/shared/components/Table";
import type { AdminUser } from "../types";

const PAGE_SIZE = 20;

const ROLE_VARIANTS: Record<string, "info" | "success" | "warning" | "danger"> = {
  user: "info",
  premium: "success",
  admin: "warning",
};

export default function UsersTab() {
  const { t } = useTranslation("admin");
  const [roleFilter, setRoleFilter] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useUsers({
    role: roleFilter || undefined,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });
  const updateRole = useUpdateUserRole();

  const ROLES = [
    { value: "", label: t("users.allRoles") },
    { value: "user", label: t("users.roleUser") },
    { value: "premium", label: t("users.rolePremium") },
    { value: "admin", label: t("users.roleAdmin") },
  ];

  const columns: Column<AdminUser>[] = [
    { key: "email", header: t("users.email") },
    {
      key: "role",
      header: t("users.role"),
      render: (user) => (
        <Badge variant={ROLE_VARIANTS[user.role] ?? "info"}>{user.role}</Badge>
      ),
    },
    {
      key: "created_at",
      header: t("users.created"),
      render: (user) => new Date(user.created_at).toLocaleDateString(),
    },
    {
      key: "actions",
      header: t("users.actions"),
      render: (user) => (
        <Select
          options={ROLES.filter((r) => r.value && r.value !== user.role)}
          value=""
          placeholder={t("users.changeRole")}
          onChange={(newRole) => {
            if (newRole && confirm(t("users.confirmRoleChange", { email: user.email, role: newRole }))) {
              updateRole.mutate({ userId: user.id, role: newRole });
            }
          }}
        />
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Select
          options={ROLES}
          value={roleFilter}
          onChange={(v) => {
            setRoleFilter(v);
            setPage(1);
          }}
        />
        {isLoading && (
          <span className="text-sm text-text-tertiary">{t("users.loading")}</span>
        )}
      </div>
      <Table
        columns={columns}
        data={data?.users ?? []}
        keyExtractor={(u) => u.id}
        emptyMessage={t("users.noUsers")}
      />
      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} />
    </div>
  );
}
