import { Button } from "@/components/ui/button"
import { ThemeToggle } from "@/components/layout/ThemeToggle"

export function Header({ onVerIgnorados }: { onVerIgnorados?: () => void }) {
  return <header className="border-b border-border bg-card">
    <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
      <div className="flex items-center gap-2"><img src="/logo-icon.svg" alt="" className="size-8" /><h1 className="text-lg font-semibold">ProspectOS Demo</h1></div>
      <div className="flex items-center gap-2">
        {onVerIgnorados && <Button variant="ghost" size="sm" onClick={onVerIgnorados}>Ignorados</Button>}
        <ThemeToggle />
      </div>
    </div>
  </header>
}
