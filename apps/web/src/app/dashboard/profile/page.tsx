import type { Metadata } from "next";
import Profile from "./profile-form";

export const metadata: Metadata = { title: "My Profile | SmartCV AI" };

export default function ProfilePage() {
  return <Profile />;
}
