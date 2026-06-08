import { RegisterForm } from "@/components/auth/RegisterForm";

export default function RegisterPage() {
  return (
    <main className="grid min-h-screen place-items-center overflow-hidden bg-[radial-gradient(circle_at_top,rgba(37,99,235,0.28),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(196,168,75,0.13),transparent_32%),#020617] px-4 py-8">
      <RegisterForm />
    </main>
  );
}