import { BrowserRouter } from "react-router-dom"
import { QueryClientProvider } from "@tanstack/react-query"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Toaster } from "@/components/ui/sonner"
import { queryClient } from "@/lib/queryClient"
import { LeadsMapsPage } from "@/pages/LeadsMapsPage"

export default function App() {
  return <QueryClientProvider client={queryClient}><TooltipProvider>
    <BrowserRouter><LeadsMapsPage /></BrowserRouter>
    <Toaster position="bottom-right" richColors />
  </TooltipProvider></QueryClientProvider>
}
