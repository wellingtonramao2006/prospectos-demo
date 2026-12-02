import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { FileDown, Flame } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useLeadMutations } from "@/hooks/useLeadMutations"
import { formatarNota } from "@/lib/formatters"
import { SiteStatusBadge } from "@/components/leads/SiteStatusBadge"
import { LeadStatusSelect } from "@/components/lead-detail/LeadStatusSelect"
import { LeadTagsFollowupForm } from "@/components/lead-detail/LeadTagsFollowupForm"
import { LeadObservacoesForm } from "@/components/lead-detail/LeadObservacoesForm"
import { LeadHistoryAccordion } from "@/components/lead-detail/LeadHistoryAccordion"
import { DeleteLeadButton } from "@/components/lead-detail/DeleteLeadButton"
import { LeadEntregaControl } from "@/components/lead-detail/LeadEntregaControl"
import type { Lead } from "@/types/lead"

interface LeadDetailModalProps {
  lead: Lead | null
  onClose: () => void
}

export function LeadDetailModal({ lead, onClose }: LeadDetailModalProps) {
  const mutations = useLeadMutations(lead?.place_id ?? "")

  if (!lead) return null

  return (
    <Dialog open={Boolean(lead)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-[calc(100%-2rem)] overflow-y-auto p-0 sm:max-w-6xl">
        <DialogHeader className="border-b border-border px-6 py-4">
          <DialogTitle>{lead.nome}</DialogTitle>
          <p className="text-sm text-muted-foreground">
            {lead.categoria || "Sem categoria"} · {lead.endereco || "sem endereço"} · nota{" "}
            {formatarNota(lead.nota)}
          </p>
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <SiteStatusBadge
              siteStatus={lead.site_status}
              siteProblemas={lead.site_problemas}
            />
            {lead.origem_tipo === "manual" && (
              <div className="w-full space-y-1 rounded-md border border-border px-3 py-2 text-xs text-muted-foreground">
                <p><span className="font-medium text-foreground">Fonte:</span> {lead.origem}</p>
                {lead.origem_url && <p className="break-all">URL de referência: {lead.origem_url}</p>}
                <p><span className="font-medium text-foreground">Evidência informada:</span> {lead.evidencia}</p>
                <p>Observação manual, sem confirmação automática.</p>
              </div>
            )}
            <span
              className="inline-flex items-center gap-0.5 rounded-full bg-primary/10 px-1.5 py-0.5 text-xs font-medium text-primary"
              title="Score de prioridade"
            >
              <Flame className="size-3" />
              {lead.score}
            </span>
          </div>
        </DialogHeader>

        <div className="grid gap-6 p-6 lg:grid-cols-2">
          <div className="space-y-5">
            <LeadStatusSelect
              status={lead.status}
              onChange={(status) => mutations.atualizarStatus.mutate(status)}
            />

            <LeadEntregaControl
              placeId={lead.place_id}
              status={lead.status}
              entregueEm={lead.entregue_em}
            />

            <LeadTagsFollowupForm
              lead={lead}
              onSalvar={(input) => mutations.salvarTagsFollowup.mutate(input)}
              salvando={mutations.salvarTagsFollowup.isPending}
            />

            <hr className="border-border" />

            <LeadObservacoesForm
              lead={lead}
              onSalvar={(obs) => mutations.salvarObservacoes.mutate(obs)}
              salvando={mutations.salvarObservacoes.isPending}
            />

            <hr className="border-border" />

            <LeadHistoryAccordion placeId={lead.place_id} />
          </div>

          <div className="space-y-3">
              <h3 className="text-sm font-medium">Relatório local e ações</h3>
              <p className="text-xs text-muted-foreground">O diagnóstico usa apenas as observações e campos do cadastro. Nenhuma API externa é chamada.</p>
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                {lead.site_status === "site_ok" ? (
                  <p className="text-xs text-muted-foreground">
                    Sem falhas técnicas registradas; não há diagnóstico de venda para este lead.
                  </p>
                ) : (
                  <Button
                    size="sm"
                    variant="outline"
                    asChild
                  >
                    <a href={`/api/leads/${encodeURIComponent(lead.place_id)}/diagnostico.pdf`}>
                      <FileDown className="size-4" />
                      Baixar diagnóstico (PDF)
                    </a>
                  </Button>
                )}

                <DeleteLeadButton
                  nomeLead={lead.nome}
                  definitivo={lead.status === "ignorado"}
                  onConfirmar={() => {
                    if (lead.status === "ignorado") {
                      mutations.excluirDefinitivamente.mutate(undefined, {
                        onSuccess: onClose,
                      })
                    } else {
                      mutations.ignorar.mutate(lead.status, { onSuccess: onClose })
                    }
                  }}
                />
              </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}
