import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import Table from "@/shared/components/Table";
import Pagination from "@/shared/components/Pagination";
import Select from "@/shared/components/Select";
import Badge from "@/shared/components/Badge";
import Modal from "@/shared/components/Modal";
import Button from "@/shared/components/Button";
import LoadingSpinner from "@/shared/components/LoadingSpinner";
import { useUsers, useUpdateUserRole, useGdprPendingDeletions, usePurgeUser } from "../hooks";
import type { Column } from "@/shared/components/Table";
import type { UserResponse } from "@/api/types";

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
  const [pendingChange, setPendingChange] = useState<{ userId: string; email: string; role: string } | null>(null);
  const [pendingPurge, setPendingPurge] = useState<{ userId: string; email: string } | null>(null);

  const { data, isLoading } = useUsers({
    role: roleFilter || undefined,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });
  const updateRole = useUpdateUserRole();
  const { data: gdprData, isLoading: gdprLoading } = useGdprPendingDeletions();
  const purgeUser = usePurgeUser();

  const ROLES = [
    { value: "", label: t("users.allRoles") },
    { value: "user", label: t("users.roleUser") },
    { value: "premium", label: t("users.rolePremium") },
    { value: "admin", label: t("users.roleAdmin") },
  ];

  const columns: Column<UserResponse>[] = [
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
          aria-label={t("users.changeRole")}
          onChange={(newRole) => {
            if (newRole) {
              setPendingChange({ userId: user.id, email: user.email, role: newRole });
            }
          }}
        />
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / PAGE_SIZE));

  const gdprColumns: Column<UserResponse>[] = [
    { key: "email", header: t("users.email") },
    {
      key: "role",
      header: t("users.role"),
      render: (user) => (
        <Badge variant={ROLE_VARIANTS[user.role] ?? "info"}>{user.role}</Badge>
      ),
    },
    {
      key: "deletion_requested_at",
      header: t("users.gdprDeletionRequestedAt"),
      render: (user) => user.deletion_requested_at ? new Date(user.deletion_requested_at).toLocaleDateString() : "--",
    },
    {
      key: "actions",
      header: t("users.actions"),
      render: (user) => (
        <Button
          variant="danger"
          onClick={() => setPendingPurge({ userId: user.id, email: user.email })}
        >
          {t("users.gdprPurge")}
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Select
          options={ROLES}
          value={roleFilter}
          aria-label={t("users.filterByRole")}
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

      <Modal open={!!pendingChange} onClose={() => setPendingChange(null)}>
        <h3 className="mb-2 text-lg font-semibold text-text-primary">
          {t("users.confirmTitle")}
        </h3>
        <p className="mb-4 text-sm text-text-tertiary">
          {t("users.confirmRoleChange", {
            email: pendingChange?.email,
            role: pendingChange?.role,
          })}
        </p>
        <div className="flex gap-3">
          <Button
            variant="primary"
            onClick={() => {
              if (pendingChange) {
                updateRole.mutate({ userId: pendingChange.userId, role: pendingChange.role });
              }
              setPendingChange(null);
            }}
          >
            {t("users.confirmButton")}
          </Button>
          <Button variant="secondary" onClick={() => setPendingChange(null)}>
            {t("users.cancelButton")}
          </Button>
        </div>
      </Modal>

      <div className="mt-8 space-y-4">
        <h2 className="text-lg font-semibold text-text-primary">{t("users.gdprTitle")}</h2>
        {gdprLoading ? (
          <LoadingSpinner />
        ) : (
          <Table
            columns={gdprColumns}
            data={gdprData?.users ?? []}
            keyExtractor={(u) => u.id}
            emptyMessage={t("users.gdprNoUsers")}
          />
        )}
      </div>

      <Modal open={!!pendingPurge} onClose={() => setPendingPurge(null)}>
        <h3 className="mb-2 text-lg font-semibold text-text-primary">
          {t("users.gdprConfirmTitle")}
        </h3>
        <p className="mb-4 text-sm text-text-tertiary">
          {t("users.gdprConfirmText", { email: pendingPurge?.email })}
        </p>
        <div className="flex gap-3">
          <Button
            variant="danger"
            disabled={purgeUser.isPending}
            onClick={() => {
              if (pendingPurge) {
                purgeUser.mutate(pendingPurge.userId, {
                  onSuccess: () => {
                    toast.success(t("users.gdprPurgeSuccess", { email: pendingPurge.email }));
                    setPendingPurge(null);
                  },
                  onError: () => {
                    toast.error(t("users.gdprPurgeError", { email: pendingPurge.email }));
                    setPendingPurge(null);
                  },
                });
              }
            }}
          >
            {t("users.gdprConfirmButton")}
          </Button>
          <Button variant="secondary" onClick={() => setPendingPurge(null)}>
            {t("users.cancelButton")}
          </Button>
        </div>
      </Modal>
    </div>
  );
}
