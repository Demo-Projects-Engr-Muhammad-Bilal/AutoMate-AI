import { AuthLayout } from "@/features/admin/auth-layout";
import { ResetPasswordForm } from "@/features/admin/password-forms";

export default function ResetPasswordPage() {
  return (
    <AuthLayout>
      <ResetPasswordForm />
    </AuthLayout>
  );
}
