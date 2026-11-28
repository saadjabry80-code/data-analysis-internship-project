import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
      <p className="font-mono text-4xl text-gold">404</p>
      <p className="text-sm text-ink-muted">This page doesn’t exist.</p>
      <Link href="/" className="text-sm text-electric hover:underline">Back to overview</Link>
    </div>
  );
}
