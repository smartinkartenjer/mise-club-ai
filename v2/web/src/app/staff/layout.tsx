import { StaffNav } from "@/components/staff-nav";

export default function StaffLayout({ children }: LayoutProps<"/staff">) {
  return (
    <>
      <StaffNav />
      {children}
    </>
  );
}
