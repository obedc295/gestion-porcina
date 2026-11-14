import { z } from "zod"

const optionalText = (max: number, message: string) =>
  z.string().trim().max(max, message).optional().or(z.literal(""))

export const animalSchema = z
  .object({
    code: z
      .string()
      .trim()
      .min(1, "El identificador es obligatorio.")
      .max(50, "Máximo 50 caracteres."),
    name: optionalText(100, "Máximo 100 caracteres."),
    sex: optionalText(20, "Máximo 20 caracteres."),
    birth_date: z.string().optional().or(z.literal("")),
    birth_date_is_estimated: z.boolean(),
    origin: optionalText(150, "Máximo 150 caracteres."),
    production_purpose: z.enum(["fattening", "breeding_female", "breeding_male", "other"], {
      message: "Selecciona la finalidad.",
    }),
    status: z.enum(["active", "sold", "deceased", "transferred", "inactive"], {
      message: "Selecciona el estado.",
    }),
    entry_date: z.string().optional().or(z.literal("")),
    exit_date: z.string().optional().or(z.literal("")),
    notes: optionalText(2000, "Máximo 2000 caracteres."),
  })
  .superRefine((values, context) => {
    if (values.birth_date_is_estimated && !values.birth_date) {
      context.addIssue({
        code: "custom",
        path: ["birth_date"],
        message: "Indica la fecha de nacimiento estimada.",
      })
    }
    if (values.birth_date && values.birth_date > todayDate()) {
      context.addIssue({
        code: "custom",
        path: ["birth_date"],
        message: "La fecha de nacimiento no puede ser futura.",
      })
    }
    if (values.entry_date && values.birth_date && values.entry_date < values.birth_date) {
      context.addIssue({
        code: "custom",
        path: ["entry_date"],
        message: "La fecha de alta no puede ser anterior al nacimiento.",
      })
    }
    if (values.exit_date && values.entry_date && values.exit_date < values.entry_date) {
      context.addIssue({
        code: "custom",
        path: ["exit_date"],
        message: "La fecha de baja no puede ser anterior a la fecha de alta.",
      })
    }
  })

export type AnimalFormValues = z.infer<typeof animalSchema>

function todayDate() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, "0")
  const day = String(now.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}
