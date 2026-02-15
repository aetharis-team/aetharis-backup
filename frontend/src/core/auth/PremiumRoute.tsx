import { useAuthStore } from "@/store/auth";
import LockedModulePage from "./LockedModulePage";

interface PremiumRouteProps {
  children: React.ReactNode;
  moduleName?: string;
}

export default function PremiumRoute({ children, moduleName }: PremiumRouteProps) {
  const isPremium = useAuthStore((s) => s.isPremium);

  if (!isPremium) {
    return <LockedModulePage moduleName={moduleName} />;
  }

  return <>{children}</>;
}
