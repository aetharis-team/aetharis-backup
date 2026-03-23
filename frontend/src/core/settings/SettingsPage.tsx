import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import Card from "@/shared/components/Card";
import Button from "@/shared/components/Button";
import Modal from "@/shared/components/Modal";
import { useAuthStore } from "@/store/auth";
import { useExportData, useDeleteAccount, useCancelDeletion, useUpdateProfile } from "./hooks";

export default function SettingsPage() {
  const { t } = useTranslation("settings");
  const user = useAuthStore((s) => s.user);
  const fetchUser = useAuthStore((s) => s.fetchUser);
  const logout = useAuthStore((s) => s.logout);

  const exportData = useExportData();
  const deleteAccount = useDeleteAccount();
  const cancelDeletion = useCancelDeletion();
  const updateProfile = useUpdateProfile();

  const [newsletter, setNewsletter] = useState(user?.newsletter_opt_in ?? false);
  const [profileSaved, setProfileSaved] = useState(false);
  const [newsletterDirty, setNewsletterDirty] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");

  const hasPendingDeletion = !!user?.deletion_requested_at;

  function handleExport() {
    exportData.mutate(undefined, {
      onSuccess: (data) => {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "aetharis-data-export.json";
        a.click();
        URL.revokeObjectURL(url);
      },
      onError: () => toast.error(t("export.error")),
    });
  }

  function handleNewsletterChange() {
    setNewsletter((prev) => !prev);
    setNewsletterDirty(true);
    setProfileSaved(false);
  }

  function handleSaveNewsletter() {
    updateProfile.mutate(
      { newsletter_opt_in: newsletter },
      {
        onSuccess: () => {
          setProfileSaved(true);
          setNewsletterDirty(false);
          fetchUser();
        },
        onError: () => toast.error(t("profile.error")),
      },
    );
  }

  function handleDelete() {
    if (deleteConfirm !== "DELETE") return;
    deleteAccount.mutate(undefined, {
      onSuccess: () => {
        setShowDeleteModal(false);
        void logout();
      },
      onError: () => toast.error(t("deletion.error")),
    });
  }

  function handleCancelDeletion() {
    cancelDeletion.mutate(undefined, {
      onSuccess: () => {
        fetchUser();
      },
      onError: () => toast.error(t("deletion.cancelError")),
    });
  }

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">
        {t("title")}
      </h2>

      {/* Profile section */}
      <Card>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          {t("profile.heading")}
        </h3>
        <div className="space-y-3">
          <div>
            <label className="block text-xs text-text-tertiary">{t("profile.email")}</label>
            <p className="text-sm text-text-primary">{user?.email}</p>
            <p className="mt-1 text-xs text-text-tertiary">{t("profile.readOnlyNote")}</p>
          </div>
          <label className="flex items-center gap-2 text-sm text-text-primary">
            <input
              type="checkbox"
              checked={newsletter}
              onChange={handleNewsletterChange}
              className="rounded border-graphite"
              aria-label="Subscribe to newsletter"
            />
            {t("profile.newsletter")}
          </label>
          <Button
            onClick={handleSaveNewsletter}
            disabled={!newsletterDirty || updateProfile.isPending}
            variant="secondary"
          >
            {t("profile.saveNewsletter")}
          </Button>
          {profileSaved && (
            <p className="text-xs text-emission">{t("profile.saved")}</p>
          )}
        </div>
      </Card>

      {/* Export section */}
      <Card>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          {t("export.heading")}
        </h3>
        <p className="mb-3 text-sm text-text-tertiary">{t("export.description")}</p>
        <Button
          onClick={handleExport}
          disabled={exportData.isPending}
          variant="secondary"
        >
          {exportData.isPending ? t("export.downloading") : t("export.button")}
        </Button>
      </Card>

      {/* Deletion section */}
      <Card>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          {t("deletion.heading")}
        </h3>
        <p className="mb-3 text-sm text-text-tertiary">{t("deletion.description")}</p>
        {hasPendingDeletion ? (
          <div className="space-y-2">
            <p className="text-sm text-flare">{t("deletion.pending")}</p>
            <Button
              onClick={handleCancelDeletion}
              disabled={cancelDeletion.isPending}
              variant="secondary"
            >
              {t("deletion.cancelDeletion")}
            </Button>
          </div>
        ) : (
          <Button
            onClick={() => setShowDeleteModal(true)}
            variant="danger"
          >
            {t("deletion.button")}
          </Button>
        )}
      </Card>

      {/* Delete confirmation modal */}
      <Modal
        open={showDeleteModal}
        onClose={() => {
          setShowDeleteModal(false);
          setDeleteConfirm("");
        }}
      >
        <h3 className="mb-2 text-lg font-semibold text-text-primary">
          {t("deletion.modalTitle")}
        </h3>
        <p className="mb-4 text-sm text-text-tertiary">
          {t("deletion.modalDescription")}
        </p>
        <input
          type="text"
          value={deleteConfirm}
          onChange={(e) => setDeleteConfirm(e.target.value)}
          placeholder={t("deletion.inputPlaceholder")}
          className="mb-4 w-full rounded border border-graphite bg-obsidian px-3 py-2 text-sm text-text-primary placeholder-text-tertiary"
        />
        <div className="flex gap-3">
          <Button
            onClick={handleDelete}
            disabled={deleteConfirm !== "DELETE" || deleteAccount.isPending}
            variant="danger"
          >
            {t("deletion.confirm")}
          </Button>
          <Button
            onClick={() => {
              setShowDeleteModal(false);
              setDeleteConfirm("");
            }}
            variant="secondary"
          >
            {t("deletion.cancel")}
          </Button>
        </div>
      </Modal>
    </div>
  );
}
