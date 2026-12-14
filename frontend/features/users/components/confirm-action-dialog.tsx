"use client";

import React, { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { Modal } from "./modal";
import { InlineAlert } from "./inline-alert";

export interface ConfirmActionDialogProps {
  title: string;
  description?: string;
  confirmLabel: string;
  cancelLabel?: string;
  variant?: "primary" | "danger";
  size?: "sm" | "md" | "lg";
  onClose: () => void;
  /** Performs the request; throw to display the API error. */
  onConfirm: () => Promise<void>;
  /** Called after a successful request (usually closes the dialog + refreshes). */
  onSuccess: () => void;
  /** Optional synchronous validation before firing the request. */
  validate?: () => string | null;
  children?: React.ReactNode;
  errorTitle?: string;
}

/**
 * Confirmation dialog for sensitive user-management actions.
 * Handles loading, validation, and standardized API error envelopes.
 */
export function ConfirmActionDialog({
  title,
  description,
  confirmLabel,
  cancelLabel = "Cancel",
  variant = "primary",
  size = "sm",
  onClose,
  onConfirm,
  onSuccess,
  validate,
  children,
  errorTitle = "Action could not be completed",
}: ConfirmActionDialogProps) {
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const submission = useRef(false);

  // Field-level validation details from the backend envelope, e.g.
  // { role: ["Cannot demote the last active Administrator."] }
  const detailMessages = serverError
    ? Array.from(
        new Set(
          Object.values(serverError.details)
            .flat()
            .map((message) => message.trim())
            .filter(
              (message) =>
                message.length > 0 && message !== serverError.message
            )
        )
      )
    : [];

  const handleConfirm = async () => {
    if (submission.current) return;
    if (validate) {
      const message = validate();
      if (message) {
        setValidationError(message);
        return;
      }
    }

    setValidationError(null);
    setServerError(null);
    submission.current = true;
    setIsSubmitting(true);

    try {
      await onConfirm();
      setIsSubmitting(false);
      onSuccess();
    } catch (error: unknown) {
      setServerError(parseApiError(error));
      setIsSubmitting(false);
    } finally {
      submission.current = false;
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      busy={isSubmitting}
      title={title}
      description={description}
      size={size}
      footer={
        <>
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            disabled={isSubmitting}
          >
            {cancelLabel}
          </Button>
          <Button
            type="button"
            variant={variant}
            onClick={handleConfirm}
            isLoading={isSubmitting}
          >
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {serverError && (
          <InlineAlert tone="error" title={errorTitle}>
            {serverError.message}
            {detailMessages.length > 0 && (
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {detailMessages.map((message) => (
                  <li key={message}>{message}</li>
                ))}
              </ul>
            )}
          </InlineAlert>
        )}

        {validationError && (
          <InlineAlert tone="error" title="Check the form">
            {validationError}
          </InlineAlert>
        )}

        {children}
      </div>
    </Modal>
  );
}
