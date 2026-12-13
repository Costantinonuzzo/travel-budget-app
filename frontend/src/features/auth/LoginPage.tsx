import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router";
import { FormField } from "@/components/FormField";
import { login } from "./api";
import { AuthLayout, FormAlert, SubmitButton } from "./AuthLayout";
import { describeAuthError } from "./errors";
import { redirectTarget } from "./redirect";
import { type LoginValues, loginSchema } from "./schemas";

export function LoginPage() {
  const navigate = useNavigate();
  const routeState: unknown = useLocation().state;
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await login(values);
      await navigate(redirectTarget(routeState), { replace: true });
    } catch (error) {
      setFormError(describeAuthError(error));
    }
  });

  return (
    <AuthLayout title="Accedi" subtitle="Bentornato! Accedi per vedere i tuoi viaggi.">
      <form onSubmit={(e) => void onSubmit(e)} noValidate className="space-y-4">
        <FormAlert message={formError} />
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
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password")}
        />
        <SubmitButton pending={isSubmitting}>{isSubmitting ? "Accesso in corso…" : "Accedi"}</SubmitButton>
      </form>
      <p className="text-center text-sm text-slate-600">
        Non hai un account?{" "}
        <Link to="/register" state={routeState} className="font-medium text-slate-900 underline">
          Registrati
        </Link>
      </p>
    </AuthLayout>
  );
}
