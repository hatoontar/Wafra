import { PlaceholderScreen } from '@/components/placeholder-screen';

// Stand-in landing page for the farmer role after login. The real farmer
// screens exist on the unmerged `origin/frontend/auth-farmer` branch, not in
// this app yet — swap this for the real route once that branch is merged.
export default function FarmerPlaceholderScreen() {
  return (
    <PlaceholderScreen
      title="شاشات المزارع قيد الدمج"
      note="تم تسجيل دخولك بنجاح كمزارع. شاشات المزارع ستتوفر قريبًا."
    />
  );
}
