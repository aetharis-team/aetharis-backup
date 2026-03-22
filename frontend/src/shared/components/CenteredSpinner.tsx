import LoadingSpinner from "./LoadingSpinner";

export default function CenteredSpinner() {
  return (
    <div className="flex justify-center py-8">
      <LoadingSpinner size="md" />
    </div>
  );
}
