import { useEffect, useState } from "react";

type ToastProps = {
  message: string;
  type?: "success" | "error" | "info";
  onDismiss: () => void;
  duration?: number;
};

export default function Toast({
  message,
  type = "info",
  onDismiss,
  duration = 4000,
}: ToastProps) {
  useEffect(() => {
    const timer = setTimeout(onDismiss, duration);
    return () => clearTimeout(timer);
  }, [duration, onDismiss]);

  const colors = {
    success: "bg-green-800 border-green-600 text-green-100",
    error: "bg-red-900 border-red-700 text-red-100",
    info: "bg-slate-800 border-slate-600 text-slate-100",
  };

  return (
    <div
      className={`fixed bottom-4 right-4 z-50 flex items-center gap-3 px-4 py-3 rounded-lg border shadow-lg max-w-sm ${colors[type]}`}
    >
      <span className="text-sm">{message}</span>
      <button onClick={onDismiss} className="text-current opacity-60 hover:opacity-100 ml-2">
        ×
      </button>
    </div>
  );
}

export function useToast() {
  const [toast, setToast] = useState<{
    message: string;
    type: "success" | "error" | "info";
  } | null>(null);

  const show = (message: string, type: "success" | "error" | "info" = "info") =>
    setToast({ message, type });

  const dismiss = () => setToast(null);

  const ToastComponent = toast ? (
    <Toast message={toast.message} type={toast.type} onDismiss={dismiss} />
  ) : null;

  return { show, dismiss, ToastComponent };
}
