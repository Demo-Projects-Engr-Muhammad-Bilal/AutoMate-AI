import { AuthLayout } from "@/features/admin/auth-layout";
import { LoginForm } from "@/features/admin/login-form";

export default function AdminLoginPage() {
  return (
    <AuthLayout>
      <LoginForm />
    </AuthLayout>
  );
}
