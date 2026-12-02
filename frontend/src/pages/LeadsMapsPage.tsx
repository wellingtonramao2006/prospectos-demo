import { useEffect, useRef, useState } from "react"
import { Download, Plus } from "lucide-react"

import { Header } from "@/components/layout/Header"
import { Button } from "@/components/ui/button"

import { MetricsDashboard } from "@/components/dashboard/MetricsDashboard"
import { LeadFilterBar } from "@/components/filters/LeadFilterBar"
import { LeadGrid } from "@/components/leads/LeadGrid"
import { LeadDetailModal } from "@/components/lead-detail/LeadDetailModal"


import { CadastroManualModal } from "@/components/leads/CadastroManualModal"

import { useFiltrosLeads } from "@/hooks/useFiltrosLeads"

import { useLeads } from "@/hooks/useLeads"

import { urlExportarCsv } from "@/services/leadsService"
import type { Lead } from "@/types/lead"

export function LeadsMapsPage() {
  const { filtros, setFiltros, limpar, filtrosEmUso } = useFiltrosLeads()
  const buscaInputRef = useRef<HTMLInputElement>(null)
  const [placeIdSelecionado, setPlaceIdSelecionado] = useState<string | null>(
    null
  )
  const { leads } = useLeads(filtros)
  // guarda o lead do modal em estado próprio: se ele sair da lista (ex.: mudei o
  // status pra um que não passa no filtro atual), o modal continua aberto com o
  // último dado conhecido em vez de fechar sozinho no meio da interação.
  const [leadSelecionado, setLeadSelecionado] = useState<Lead | null>(null)
  useEffect(() => {
    if (placeIdSelecionado === null) {
      setLeadSelecionado(null)
      return
    }
    const atual = leads.find((l) => l.place_id === placeIdSelecionado)
    if (atual) setLeadSelecionado(atual) // atualiza enquanto o lead está visível
  }, [placeIdSelecionado, leads])
  const [cadastroManualAberto, setCadastroManualAberto] = useState(false)
  return (
    <div className="min-h-screen bg-background text-foreground">
      <Header
        onVerIgnorados={() => setFiltros((f) => ({ ...f, status: "ignorado" }))}
      />

      <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6">
        <div className="rounded-xl border border-border bg-card p-5">
          <h2 className="text-2xl font-semibold">CRM de oportunidades</h2>
          <p className="mt-1 text-sm text-muted-foreground">Demonstração local. Cadastre somente exemplos fictícios; nenhum serviço externo é acionado.</p>
        </div>

        <MetricsDashboard />



        <div className="flex flex-wrap items-center justify-between gap-2">
          <LeadFilterBar
            filtros={filtros}
            setFiltros={setFiltros}
            filtrosEmUso={filtrosEmUso}
            onLimpar={limpar}
            buscaInputRef={buscaInputRef}
          />
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setCadastroManualAberto(true)}>
              <Plus className="size-4" />
              <span>Adicionar manualmente</span>
            </Button>
            <Button variant="outline" size="sm" asChild>
              <a href={urlExportarCsv(filtros)}>
                <Download className="size-4" />
                <span className="hidden sm:inline">Exportar CSV</span>
              </a>
            </Button>
          </div>
        </div>

        <LeadGrid
          filtros={filtros}
          filtrosEmUso={filtrosEmUso}
          onLimparFiltros={limpar}
          onSelecionarLead={(lead) => setPlaceIdSelecionado(lead.place_id)}
          />
      </main>

      <LeadDetailModal
        lead={leadSelecionado}
        onClose={() => setPlaceIdSelecionado(null)}
      />


      <CadastroManualModal
        aberto={cadastroManualAberto}
        onFechar={() => setCadastroManualAberto(false)}
      />

    </div>
  )
}
