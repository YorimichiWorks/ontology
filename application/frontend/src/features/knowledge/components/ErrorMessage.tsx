export function ErrorMessage({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="whitespace-pre-line rounded-lg border border-destructive/40 p-3 text-sm text-destructive"
    >
      {message}
    </p>
  )
}
