import { useRef, useState } from "react";
import { AlertCircle, Loader2, UploadCloud } from "lucide-react";

const ALLOWED_TYPES = new Set(["application/pdf", "image/jpeg", "image/png"]);
const MAX_SIZE_MB = 15;

interface UploadDropzoneProps {
  uploading: boolean;
  onFileSelected: (file: File) => void;
}

export function UploadDropzone({ uploading, onFileSelected }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const validateAndEmit = (file: File) => {
    setValidationError(null);
    if (!ALLOWED_TYPES.has(file.type)) {
      setValidationError("Unsupported file type. Please upload a PDF, JPG, or PNG invoice.");
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setValidationError(`File exceeds the ${MAX_SIZE_MB} MB upload limit.`);
      return;
    }
    onFileSelected(file);
  };

  return (
    <div className="space-y-3">
      <div
        role="button"
        tabIndex={uploading ? -1 : 0}
        aria-label="Upload invoice PDF or image"
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          const file = e.dataTransfer.files?.[0];
          if (file) validateAndEmit(file);
        }}
        onClick={() => !uploading && inputRef.current?.click()}
        onKeyDown={(e) => {
          if (!uploading && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
          dragActive
            ? "border-indigo-500 bg-indigo-50/50"
            : "border-slate-300 bg-white hover:border-slate-400 hover:bg-slate-50/50"
        } ${uploading ? "pointer-events-none opacity-70" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.jpg,.jpeg,.png"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) validateAndEmit(file);
            e.target.value = "";
          }}
        />

        {uploading ? (
          <>
            <Loader2 className="h-8 w-8 animate-spin text-indigo-600" />
            <p className="mt-3 text-sm font-medium text-slate-900">
              Uploading and running verification pipeline...
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Storing document privately, extracting fields, and recalculating totals
            </p>
          </>
        ) : (
          <>
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-600">
              <UploadCloud className="h-6 w-6" />
            </div>
            <p className="mt-3 text-sm font-semibold text-slate-900">
              Drop invoice PDF or image here, or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Supports PDF, scanned PDF, JPG, and PNG up to {MAX_SIZE_MB} MB
            </p>
          </>
        )}
      </div>

      {validationError ? (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{validationError}</span>
        </div>
      ) : null}
    </div>
  );
}
