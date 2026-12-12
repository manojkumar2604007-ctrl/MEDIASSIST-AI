export const DOCTOR_SPECIALIZATIONS = [
  "General Ophthalmology",
  "Retina Specialist",
  "Cataract Specialist",
  "Glaucoma Specialist",
  "Cornea Specialist",
  "Pediatric Ophthalmology",
  "Neuro-Ophthalmology",
  "Optometry",
] as const;

export const MAX_PROFILE_IMAGE_BYTES = 2 * 1024 * 1024;
export const ALLOWED_IMAGE_MIME_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
] as const;

const PHONE_REGEX = /^\+?[0-9\s\-().]{7,20}$/;
const REG_NO_REGEX = /^[A-Za-z0-9\-/ ]{4,40}$/;

export function validateOptionalPhone(
  value: string,
  label = "Phone number"
): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  if (!PHONE_REGEX.test(trimmed)) {
    return `${label} must be 7 to 20 valid digits or symbols (+, -, spaces, parentheses).`;
  }
  return null;
}

export function validateOptionalDateOfBirth(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  const parsed = new Date(`${trimmed}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) {
    return "Enter a valid date of birth.";
  }
  const today = new Date();
  if (parsed > today) {
    return "Date of birth cannot be in the future.";
  }
  if (today.getUTCFullYear() - parsed.getUTCFullYear() > 130) {
    return "Date of birth is outside a valid age range.";
  }
  return null;
}

export function validateExperienceYears(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  const num = Number(trimmed);
  if (!Number.isInteger(num) || num < 0 || num > 80) {
    return "Experience years must be a whole number between 0 and 80.";
  }
  return null;
}

export function validateConsultationFee(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  const num = Number(trimmed);
  if (Number.isNaN(num) || num < 0 || num > 100000) {
    return "Consultation fee must be a valid amount between 0 and 100000.";
  }
  return null;
}

export function validateRegistrationNumber(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  if (!REG_NO_REGEX.test(trimmed)) {
    return "Medical registration number must be 4 to 40 alphanumeric characters (spaces, '-' or '/' allowed).";
  }
  return null;
}

export function validateProfileImageFile(file: {
  size: number;
  type: string;
  name: string;
}): string | null {
  if (file.size <= 0) {
    return "Selected image file is empty.";
  }
  if (file.size > MAX_PROFILE_IMAGE_BYTES) {
    return "Profile image must not exceed 2 MB.";
  }
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase() ?? ""
    : "";
  const validExt = ["jpg", "jpeg", "png", "webp"].includes(ext);
  const validMime = ALLOWED_IMAGE_MIME_TYPES.includes(
    file.type as (typeof ALLOWED_IMAGE_MIME_TYPES)[number]
  );
  if (!validMime && !validExt) {
    return "Only JPG, JPEG, PNG, and WebP images are supported.";
  }
  return null;
}

export function formatFieldLabel(field: string): string {
  return field
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}
