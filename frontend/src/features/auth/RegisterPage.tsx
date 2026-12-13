import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router";
import { FormField } from "@/components/FormField";
import { register as registerUser } from "./api";
import { AuthLayout, FormAlert, SubmitButton } from "./AuthLayout";
import { describeAuthError, serverFieldErrors } from "./errors";
import { redirectTarget } from "./redirect";
import { PASSWORD_MIN_LENGTH, type RegisterValues, registerSchema } from "./schemas";

const FORM_FIELDS = new Set<keyof RegisterValues>(["display_name", "email", "password"]);

export function RegisterPage() {
  const navigate = useNavigate();
  const routeState: unknown = useLocation().state;
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  const onSubmit = handleSubmit(async ({ display_name, email, password }) => {
    setFormError(null);
    try {
      await registerUser({ display_name, email, password });
      await navigate(redirectTarget(routeState), { replace: true });
    } catch (error) {
      const fieldErrors = serverFieldErrors(error).filter((e) =>
        FORM_FIELDS.has(e.field as keyof RegisterValues),
      );
      if (fieldErrors.length > 0) {
        for (const { field, message } of fieldErrors) {
          setError(field as keyof RegisterValues, { message });
        }
      } else {
        setFormError(describeAuthError(error));
      }
    }
  });

  return (
    <AuthLayout title="Crea un account" subtitle="Organizza viaggi di gruppo senza sforare il budget.">
      <form onSubmit={(e) => void onSubmit(e)} noValidate className="space-y-4">
        <FormAlert message={formError} />
        <FormField
          label="Nome visualizzato"
          autoComplete="nickname"
          error={errors.display_name?.message}
          {...register("display_name")}
        />
        <FormField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email")}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint={`Almeno ${PASSWORD_MIN_LENGTH} caratteri. Una frase lunga è più sicura di simboli strani.`}
          error={errors.password?.message}
          {...register("password")}
        />
        <FormField
          label="Conferma password"
          type="password"
          autoComplete="new-password"
          error={errors.confirm_password?.message}
          {...register("confirm_password")}
        />
        <SubmitButton pending={isSubmitting}>
          {isSubmitting ? "Creazione account…" : "Crea account"}
        </SubmitButton>
      </form>
      <p className="text-center text-sm text-slate-600">
        Hai già un account?{" "}
        <Link to="/login" state={routeState} className="font-medium text-slate-900 underline">
          Accedi
        </Link>
      </p>
    </AuthLayout>
  );
}
