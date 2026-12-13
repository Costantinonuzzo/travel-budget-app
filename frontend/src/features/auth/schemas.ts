import { z } from "zod";

// Specchio delle regole del backend (app/core/passwords.py): il server resta l'autorità.
export const PASSWORD_MIN_LENGTH = 10;
export const PASSWORD_MAX_LENGTH = 128;

const email = z.email({ error: "Inserisci un'email valida." });

export const loginSchema = z.object({
  email,
  password: z.string().min(1, { error: "Inserisci la password." }),
});

export const registerSchema = z
  .object({
    display_name: z
      .string()
      .trim()
      .min(1, { error: "Come vuoi che ti vedano gli altri?" })
      .max(100, { error: "Massimo 100 caratteri." }),
    email,
    password: z
      .string()
      .min(PASSWORD_MIN_LENGTH, { error: `Almeno ${PASSWORD_MIN_LENGTH} caratteri.` })
      .max(PASSWORD_MAX_LENGTH, { error: `Massimo ${PASSWORD_MAX_LENGTH} caratteri.` }),
    confirm_password: z.string(),
  })
  .refine((data) => data.password === data.confirm_password, {
    path: ["confirm_password"],
    error: "Le due password non coincidono.",
  });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
