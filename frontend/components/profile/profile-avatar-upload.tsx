"use client";

import { useRef, useState, type ChangeEvent } from "react";
import Image from "next/image";
import { AlertCircle, Camera, Loader2, Trash2, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import { validateProfileImageFile } from "@/lib/profile-validation";
import { deleteMyProfileImage, uploadMyProfileImage } from "@/services/profile";

interface ProfileAvatarUploadProps {
  fullName: string;
  imageUrl: string | null;
  hasImage: boolean;
  onImageChanged: () => Promise<void>;
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "MA";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function ProfileAvatarUpload({
  fullName,
  imageUrl,
  hasImage,
  onImageChanged,
}: ProfileAvatarUploadProps) {
  const { authorizedRequest } = useAuth();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }

    const validationError = validateProfileImageFile(file);
    if (validationError) {
      setFeedback({ type: "error", text: validationError });
      return;
    }

    setFeedback(null);
    setUploading(true);
    try {
      const result = await uploadMyProfileImage(authorizedRequest, file);
      if (result.ok) {
        setFeedback({ type: "success", text: "Profile picture updated." });
        await onImageChanged();
        return;
      }
      setFeedback({
        type: "error",
        text: result.errorMessage || "Unable to upload profile image.",
      });
    } finally {
      setUploading(false);
    }
  };

  const handleRemove = async () => {
    setFeedback(null);
    setRemoving(true);
    try {
      const result = await deleteMyProfileImage(authorizedRequest);
      if (result.ok) {
        setFeedback({ type: "success", text: "Profile picture removed." });
        await onImageChanged();
        return;
      }
      setFeedback({
        type: "error",
        text: result.errorMessage || "Unable to remove profile image.",
      });
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="space-y-3 rounded-2xl border border-slate-200/80 bg-slate-50/60 p-4">
      <div className="flex flex-wrap items-center gap-4">
        <div className="relative flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border border-sky-200 bg-sky-50 text-lg font-bold text-[#0f3460]">
          {imageUrl ? (
            <Image
              src={imageUrl}
              alt={`${fullName} profile`}
              width={80}
              height={80}
              unoptimized
              className="h-full w-full object-cover"
            />
          ) : (
            <span>{getInitials(fullName)}</span>
          )}
        </div>

        <div className="flex-1 space-y-2">
          <div>
            <p className="text-sm font-semibold text-[#0f2b4c]">Profile Picture</p>
            <p className="text-xs text-slate-500">
              Private Supabase Storage · JPG, JPEG, PNG, or WebP up to 2 MB.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={inputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
              onChange={(e) => void handleFileChange(e)}
              className="hidden"
              aria-label="Choose profile picture file"
            />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={uploading || removing}
              onClick={() => inputRef.current?.click()}
            >
              {uploading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  Uploading...
                </>
              ) : (
                <>
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                  {hasImage ? "Replace Photo" : "Upload Photo"}
                </>
              )}
            </Button>

            {hasImage ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={uploading || removing}
                onClick={() => void handleRemove()}
              >
                {removing ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Trash2 className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                )}
                Remove
              </Button>
            ) : null}
          </div>
        </div>
      </div>

      {hasImage && !imageUrl ? (
        <p className="flex items-center gap-1.5 text-xs text-amber-800">
          <Camera className="h-3.5 w-3.5" aria-hidden="true" />
          Profile image is recorded; configure Supabase Storage credentials to load signed preview URLs.
        </p>
      ) : null}

      {feedback ? (
        <div
          className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
            feedback.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{feedback.text}</span>
        </div>
      ) : null}
    </div>
  );
}
