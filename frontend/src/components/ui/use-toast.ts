import { useState, useEffect } from "react";

interface Toast {
  id: string;
  title?: string;
  description?: string;
  variant?: "default" | "destructive";
}

let subscribers: ((toasts: Toast[]) => void)[] = [];
let toasts: Toast[] = [];

export function useToast() {
  const [localToasts, setLocalToasts] = useState<Toast[]>(toasts);

  useEffect(() => {
    subscribers.push(setLocalToasts);
    return () => {
      subscribers = subscribers.filter((s) => s !== setLocalToasts);
    };
  }, []);

  const toast = ({ title, description, variant = "default" }: Omit<Toast, "id">) => {
    const id = Math.random().toString(36).substr(2, 9);
    const newToast = { id, title, description, variant };
    toasts = [...toasts, newToast];
    subscribers.forEach((s) => s(toasts));

    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
      subscribers.forEach((s) => s(toasts));
    }, 5000);
  };

  return { toast, toasts: localToasts };
}
