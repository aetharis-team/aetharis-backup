import { useState } from "react";
import Table from "@/shared/components/Table";
import Pagination from "@/shared/components/Pagination";
import Select from "@/shared/components/Select";
import Badge from "@/shared/components/Badge";
import { useUsers, useUpdateUserRole } from "../api";
import type { Column } from "@/shared/components/Table";
import type { AdminUser } from "../types";

const ROLES = [
  { value: "", label: "All roles" },
  { value: "user", label: "User" },
  { value: "premium", label: "Premium" },
  { value: "admin", label: "Admin" },
];

const PAGE_SIZE = 20;

const ROLE_VARIANTS: Record<string, "default" | "info" | "success" | "warning"> = {
  user: "default",
  premium: "info",
  admin: "warning",
};

export default function UsersTab() {
  const [roleFilter, setRoleFilter] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useUsers({
    role: roleFilter || undefined,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });
  const updateRole = useUpdateUserRole();

  const columns: Column<AdminUser>[] = [
    { key: "email", header: "Email" },
    {
      key: "role",
      header: "Role",
      render: (user) => (
        <Badge variant={ROLE_VARIANTS[user.role] ?? "default"}>{user.role}</Badge>
      ),
    },
    {
      key: "created_at",
      header: "Created",
      render: (user) => new Date(user.created_at).toLocaleDateString(),
    },
    {
      key: "actions",
      header: "Actions",
      render: (user) => (
        <Select
          options={ROLES.filter((r) => r.value && r.value !== user.role)}
          value=""
          placeholder="Change role"
          onChange={(newRole) => {
            if (newRole && confirm(`Change ${user.email} to ${newRole}?`)) {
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
          <span className="text-sm text-text-tertiary">Loading...</span>
        )}
      </div>
      <Table
        columns={columns}
        data={data?.users ?? []}
        keyExtractor={(u) => u.id}
        emptyMessage="No users found"
      />
      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} />
    </div>
  );
}
