import { LoginForm } from "@/components/LoginForm";
import { isGoogleLoginEnabled } from "@/auth";

export default function LoginPage() {
  return (
    <main className="page-wrap flex min-h-screen items-center py-10">
      <div className="card mx-auto w-full max-w-md">
        <h1 className="text-2xl font-semibold">Galleri Uthuset</h1>
        <p className="muted mt-2 mb-6">Logg inn for å se og registrere verk. Bare godkjente e-postadresser har tilgang.</p>
        <LoginForm googleEnabled={isGoogleLoginEnabled()} />
      </div>
    </main>
  );
}
