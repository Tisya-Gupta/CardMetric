"use client";

import { PageHeader } from "@/components/layout/page";
import { ConsentSettings, ProfileSettings } from "@/features/account/profile-settings";
import { FactSettings, RewardStyleSettings } from "@/features/account/reward-settings";
import { DeleteAccount, DownloadData, PasswordSettings } from "@/features/account/security-settings";
import { useMe } from "@/hooks/use-session";

export default function Settings() {
  const { data: user } = useMe();
  if (!user) return null;
  return (
    <>
      <PageHeader title="Settings and privacy" />
      <div className="space-y-6">
        <ProfileSettings user={user} />
        <RewardStyleSettings user={user} />
        <FactSettings user={user} />
        <ConsentSettings user={user} />
        <PasswordSettings />
        <DownloadData />
        <DeleteAccount />
      </div>
    </>
  );
}
