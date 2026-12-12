import { AuthLayout } from "@/features/admin/auth-layout";
import { ForgotPasswordForm } from "@/features/admin/password-forms";

export default function ForgotPasswordPage() {
  return (
    <AuthLayout>
      <ForgotPasswordForm />
    </AuthLayout>
  );
}
