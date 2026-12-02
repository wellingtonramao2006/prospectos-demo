import { useMutation } from "@tanstack/react-query"
import { CheckCircle2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { useInvalidarLeads } from "@/hooks/useInvalidarLeads"
import { leadsService } from "@/services/leadsService"
import type { StatusLead } from "@/types/lead"

interface LeadEntregaControlProps {
  placeId: string
  status: StatusLead
  entregueEm: string | null
}

export function LeadEntregaControl({ placeId, status, entregueEm }: LeadEntregaControlProps) {
  const invalidarLeads = useInvalidarLeads()
  const atualizarEntrega = useMutation({
    mutationFn: (entregue: boolean) => leadsService.atualizarEntrega(placeId, entregue),
    onSuccess: (resposta) => {
      invalidarLeads()
      toast.success(resposta.entregue_em ? "Entrega do serviço registrada." : "Registro de entrega removido.")
    },
    onError: (erro) => toast.error(erro.message),
  })

  return (
    <section className="space-y-2 border-t border-border pt-4" aria-label="Entrega do serviço">
      <h3 className="text-sm font-medium">Entrega do serviço</h3>
      {entregueEm ? (
        <p className="flex items-center gap-1.5 text-sm text-success">
          <CheckCircle2 className="size-4" />
          Entregue em {new Date(entregueEm).toLocaleDateString("pt-BR")}
        </p>
      ) : (
        <p className="text-xs text-muted-foreground">
          {status === "fechou" ? "Ainda não registrada." : "Disponível depois que a venda for marcada como fechada."}
        </p>
      )}
      {status === "fechou" && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={atualizarEntrega.isPending}
          onClick={() => atualizarEntrega.mutate(!entregueEm)}
        >
          {entregueEm ? "Desfazer registro" : "Marcar serviço como entregue"}
        </Button>
      )}
    </section>
  )
}