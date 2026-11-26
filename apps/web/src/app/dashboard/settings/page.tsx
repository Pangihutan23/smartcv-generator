import type { Metadata } from "next";
import AccountSettings from "./settings-panel";

export const metadata: Metadata = { title: "Settings | SmartCV AI" };

export default function SettingsPage() {
  return <AccountSettings />;
}
